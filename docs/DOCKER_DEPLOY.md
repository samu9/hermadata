# Docker deployment

The backend runs as a Docker image (`ghcr.io/samu9/hermadata-backend`) started
with docker compose on the droplet. Each stage (`test`, `prod`) is a GitHub
environment, a directory on the droplet, a localhost port and an nginx vhost.
The frontend is still a static build that nginx serves.

| Piece | Where |
| --- | --- |
| Image | `backend/Dockerfile`, tagged with the commit SHA and the stage name |
| Compose file | `deploy/compose.yml`, copied to `$DEPLOY_DIR/compose.yml` by CI |
| App settings (secrets) | `$DEPLOY_DIR/app.env`, written by hand, never by CI |
| Compose variables | `$DEPLOY_DIR/.env`, rewritten by CI on every deploy |
| nginx vhost | `deploy/nginx/hermadata.conf.template` |
| Workflow | `.github/workflows/deploy-docker.yml` (manual: stage + component) |

On every backend deploy the workflow does:

1. build the image and push `:<sha>` and `:<stage>` to GHCR
2. copy `compose.yml` and write `.env`
3. `docker compose pull`
4. `docker compose run --rm backend alembic upgrade head`
5. `docker compose up -d --wait` (waits for the healthcheck)
6. prune hermadata images no longer used by any container

The container listens on `127.0.0.1:$BACKEND_PORT` only, restarts on its own
(also after a reboot, since `docker.service` is enabled), is capped at
`MEM_LIMIT` (default 384m) and keeps at most 5 × 10 MB of logs.

## Stages

| Stage | Domain | `DEPLOY_DIR` | `BACKEND_PORT` | `WWW_DIR` | `AWS_PROFILE` |
| --- | --- | --- | --- | --- | --- |
| test | `test.data.rifugiohermada.it` | `/opt/hermadata-test` | `8889` | `/var/www/hermadata-test` | `hermadata-test` |
| prod | `data.rifugiohermada.it` | `/opt/hermadata-prod` | `8888` | `/var/www/hermadata` | `hermadata` |

Prod still runs on pm2 from `/opt/hermadata` (deployed by `deploy.yml`)
until it is moved over, see [Moving prod to Docker](#moving-prod-to-docker).

## One-time setup of a stage

The steps below are for `test`; prod uses the values in the table above.

### 1. DNS

Add an A record `test.data` → `46.101.131.74` in the Aruba DNS panel of
`rifugiohermada.it`.

### 2. Database

On the DigitalOcean managed MySQL cluster (Databases → the cluster → Users &
Databases) create the database `hermadata_test` and the user
`hermadata_test`. DigitalOcean users can reach every database by default, so
as `doadmin` limit it to its own:

```sql
REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'hermadata_test'@'%';
GRANT ALL PRIVILEGES ON hermadata_test.* TO 'hermadata_test'@'%';
```

### 3. S3

Create the buckets `hermadata-test-documents` and `hermadata-test-images`
(eu-central-1) and an IAM user that can only access those two. Add its keys
to `~/.aws/credentials` on the droplet as profile `[hermadata-test]`, and
`region = eu-central-1` under `[profile hermadata-test]` in `~/.aws/config`.
The test stage must never get the prod keys.

### 4. Directories and settings on the droplet

```bash
sudo mkdir -p /opt/hermadata-test /var/www/hermadata-test
sudo chown cs:cs /opt/hermadata-test /var/www/hermadata-test
```

Create `/opt/hermadata-test/app.env` (`chmod 600`). Generate the auth secret
with `openssl rand -hex 32`, and never reuse the prod one:

```ini
STAGE=test
DB__URL=mysql+pymysql://hermadata_test:<password>@<cluster host>:25060/hermadata_test
STORAGE__SELECTED=s3
STORAGE__S3__BUCKET=hermadata-test-documents
STORAGE__S3__IMAGES_BUCKET=hermadata-test-images
APP__PREFERRED_PROVINCES=["PT"]
AUTH__SECRET=<openssl rand -hex 32>
AUTH__ACCESS_TOKEN_EXPIRE_MINUTES=7200
```

### 5. nginx and TLS

```bash
sed -e 's/{{SERVER_NAME}}/test.data.rifugiohermada.it/g' \
    -e 's#{{WWW_DIR}}#/var/www/hermadata-test#g' \
    -e 's/{{BACKEND_PORT}}/8889/g' \
    deploy/nginx/hermadata.conf.template > test.data.rifugiohermada.it
# copy it to the droplet, then there:
sudo mv test.data.rifugiohermada.it /etc/nginx/sites-available/
sudo ln -s /etc/nginx/sites-available/test.data.rifugiohermada.it /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d test.data.rifugiohermada.it
```

### 6. GitHub environment

Settings → Environments → New environment `test`, with these **variables**:

| Variable | test |
| --- | --- |
| `DEPLOY_DIR` | `/opt/hermadata-test` |
| `BACKEND_PORT` | `8889` |
| `AWS_PROFILE` | `hermadata-test` |
| `WWW_DIR` | `/var/www/hermadata-test` |
| `BACKEND_URL` | `https://test.data.rifugiohermada.it/api` |
| `MEM_LIMIT` (optional) | `384m` |

The SSH secrets (`SSH_PRIVATE_KEY`, `REMOTE_HOST`, `REMOTE_USER`) are the
repository-level ones already used by `deploy.yml`.

For `prod`, also add a required reviewer under the environment's protection
rules, so a prod deploy needs an explicit approval.

### 7. First deploy

Actions → **Deploy (Docker)** → stage `test`, component `both`.

The first run creates the `hermadata-backend` package on GHCR as **private**,
so the pull on the droplet fails. Make it public once (github.com/samu9 →
Packages → hermadata-backend → Package settings → Change visibility →
Public; the repository is public anyway), then re-run the failed jobs.

Then fill the database, either:

- **empty:** the deploy already ran the migrations; seed the reference data
  and create a superuser (`admin@hermadata.com` / `admin123`, change the
  password right away):

  ```bash
  cd /opt/hermadata-test
  docker compose run --rm backend sync-initial-data
  docker compose run --rm -T backend python - < create_test_user.py  # copy it from backend/
  ```

- **copy of prod:** restore a prod dump into `hermadata_test` and anonymise
  the adopters' personal data before anyone uses it. Documents and images
  point to prod S3 keys: copy them with `aws s3 sync` into the test buckets
  or accept that old files are missing.

## Day to day

Run these from the stage's `DEPLOY_DIR`:

```bash
docker compose ps                       # status and health
docker compose logs -f --tail 100       # logs
docker compose restart                  # restart
docker compose run --rm backend alembic current
docker compose run --rm backend sync-initial-data
```

**Rollback:** re-run the workflow from the older commit (Actions → Deploy
(Docker) → "Use workflow from" a tag such as `test-be-20261216-101500`). It
does not roll back migrations. To only switch the running image, set
`IMAGE_TAG=<old sha>` in `.env` and run `docker compose up -d`.

## Moving prod to Docker

Do this once the test stage has run well for a while.

1. `sudo mkdir /opt/hermadata-prod && sudo chown cs:cs /opt/hermadata-prod`
2. `cp /opt/hermadata/.env /opt/hermadata-prod/app.env`, then set
   `STAGE=prod` in it and `chmod 600` it.
3. Create the `prod` GitHub environment (values in the stages table, with
   `BACKEND_URL=https://data.rifugiohermada.it/api`, plus a required
   reviewer).
4. Stop pm2 right before deploying, because both use port 8888:
   `pm2 stop hermadata-backend && pm2 save`.
5. Run **Deploy (Docker)** with stage `prod` and component `both`.
6. Check that the site works and that `ss -ltn | grep 8888` shows `127.0.0.1`.
   If anything breaks, `docker compose down` and `pm2 start hermadata-backend`
   bring the old setup back.
7. When it has been stable: `pm2 delete hermadata-backend && pm2 save`,
   delete `deploy.yml` and `ecosystem.config.js`, and archive
   `/opt/hermadata`.
