# Docker deployment

The backend runs as a Docker image (`ghcr.io/samu9/hermadata-backend`, public)
started with docker compose on the droplet. Each stage (`test`, `prod`) is a
GitHub environment, a directory on the droplet, a localhost port, an nginx
vhost, a database and a pair of S3 buckets. The frontend is a static build
that nginx serves.

| Piece | Where |
| --- | --- |
| Image | `backend/Dockerfile`, tagged with the commit SHA and the stage name |
| Compose file | `deploy/compose.yml`, copied to `$DEPLOY_DIR/compose.yml` by CI |
| Deploy script | `deploy/deploy.sh`, copied next to it and run by CI (writes `.env`, migrates, starts) |
| App settings (secrets) | `$DEPLOY_DIR/app.env`, written by hand, never by CI |
| Compose variables | `$DEPLOY_DIR/.env`, rewritten by CI on every deploy |
| nginx vhost | `deploy/nginx/hermadata.conf.template` |
| Workflow | `.github/workflows/deploy-docker.yml` (manual: stage + component) |

On every backend deploy the workflow does:

1. build the image and push `:<sha>` and `:<stage>` to GHCR
2. copy `compose.yml` and `deploy.sh`, then run `deploy.sh`, which:
   1. writes `.env`
   2. `docker compose pull`
   3. `docker compose run --rm -T backend alembic upgrade head`
   4. `docker compose up -d --wait` (waits for the healthcheck)
   5. prunes hermadata images no longer used by any container

The container listens on `127.0.0.1:$BACKEND_PORT` only, restarts on its own
(also after a reboot, since `docker.service` is enabled), is capped at
`MEM_LIMIT` (default 384m) and keeps at most 5 × 10 MB of logs.

Deploy to `test` first, check it there, then deploy the same commit to
`prod`:

```bash
gh workflow run deploy-docker.yml -f stage=test -f component=both
gh workflow run deploy-docker.yml -f stage=prod -f component=both
```

## Stages

| | test | prod |
| --- | --- | --- |
| URL | https://data-test.rifugiohermada.it | https://data.rifugiohermada.it |
| `DEPLOY_DIR` | `/opt/hermadata-test` | `/opt/hermadata-prod` |
| `BACKEND_PORT` | `8889` | `8890` |
| `WWW_DIR` | `/var/www/hermadata-test` | `/var/www/hermadata` |
| `MEM_LIMIT` | `256m` | `384m` (default) |
| Database | `hermadata_test` (user `hermadata_test`) | `hermadata` (user `hermadata`) |
| S3 buckets | `hermadata-documents-test`, `hermadata-images-test` | `hermadata-documents`, `hermadata-images` |
| `AWS_PROFILE` / IAM user | `hermadata-test` | `hermadata` |

All buckets are in eu-central-1. Each IAM user can only reach its own stage's
buckets (list + get/put/delete objects). Local development uses a third pair,
`hermadata-documents-dev` / `hermadata-images-dev`, with the IAM user
`hermadata-dev-local` (policy `hermdata-dev`).

## Setting up a stage

How `test` was set up; repeat with new names for another stage.

### 1. DNS

An A record `data-test` → `46.101.131.74` in the Aruba DNS panel of
`rifugiohermada.it`.

### 2. Database

On the DigitalOcean managed MySQL cluster (Databases → the cluster → Users &
Databases) create the database `hermadata_test` and the user
`hermadata_test`. DigitalOcean users can reach every database by default, so
log in as `doadmin` from the droplet:

```bash
mysql -h <cluster host> -P 25060 -u doadmin -p --ssl-mode=REQUIRED
```

and limit it to its own database:

```sql
REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'hermadata_test'@'%';
GRANT ALL PRIVILEGES ON hermadata_test.* TO 'hermadata_test'@'%';
```

Check: logged in as `hermadata_test`, `USE hermadata;` must fail with
`Access denied`.

### 3. S3 buckets and keys

With an AWS profile that can manage S3 and IAM (`aws login --profile <name>`
gives temporary credentials for your console user):

```bash
P="--profile <admin profile>"
for b in hermadata-documents-test hermadata-images-test; do
  aws s3api create-bucket $P --bucket $b --region eu-central-1 \
    --create-bucket-configuration LocationConstraint=eu-central-1 \
    --object-ownership BucketOwnerEnforced
  aws s3api put-public-access-block $P --bucket $b --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
  aws s3api put-bucket-encryption $P --bucket $b --server-side-encryption-configuration \
    '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
done
aws iam create-user $P --user-name hermadata-test
aws iam create-policy $P --policy-name hermadata-test --policy-document file://policy.json
aws iam attach-user-policy $P --user-name hermadata-test \
  --policy-arn arn:aws:iam::<account id>:policy/hermadata-test
```

`policy.json`: exactly the S3 calls the backend makes.

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "ListTestBuckets",
            "Effect": "Allow",
            "Action": ["s3:ListBucket"],
            "Resource": [
                "arn:aws:s3:::hermadata-documents-test",
                "arn:aws:s3:::hermadata-images-test"
            ]
        },
        {
            "Sid": "RWObjectsInTestBuckets",
            "Effect": "Allow",
            "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
            "Resource": [
                "arn:aws:s3:::hermadata-documents-test/*",
                "arn:aws:s3:::hermadata-images-test/*"
            ]
        }
    ]
}
```

The frontend opens documents through presigned URLs with `window.open` and
images go through the backend, so the buckets need no CORS rules.

Then create an access key for the user (`aws iam create-access-key`) and add
it to `~/.aws` on the droplet; both files `chmod 600`:

```ini
# ~/.aws/credentials
[hermadata-test]
aws_access_key_id = ...
aws_secret_access_key = ...

# ~/.aws/config
[profile hermadata-test]
region = eu-central-1
```

The containers mount the whole `~/.aws`; only `AWS_PROFILE` picks the key.

### 4. Directories and settings on the droplet

```bash
sudo mkdir -p /opt/hermadata-test /var/www/hermadata-test
sudo chown cs:cs /opt/hermadata-test /var/www/hermadata-test
```

Create `/opt/hermadata-test/app.env` (`chmod 600`). Generate the auth secret
with `openssl rand -hex 32` and never reuse another stage's: a token signed
with it would be valid there too.

```ini
STAGE=test
DB__URL=mysql+pymysql://hermadata_test:<password>@<cluster host>:25060/hermadata_test
STORAGE__SELECTED=s3
STORAGE__S3__BUCKET=hermadata-documents-test
STORAGE__S3__IMAGES_BUCKET=hermadata-images-test
APP__PREFERRED_PROVINCES=["PT"]
AUTH__SECRET=<openssl rand -hex 32>
AUTH__ACCESS_TOKEN_EXPIRE_MINUTES=7200
```

### 5. nginx and TLS

```bash
sed -e 's/{{SERVER_NAME}}/data-test.rifugiohermada.it/g' \
    -e 's#{{WWW_DIR}}#/var/www/hermadata-test#g' \
    -e 's/{{BACKEND_PORT}}/8889/g' \
    deploy/nginx/hermadata.conf.template > data-test.rifugiohermada.it
# copy it to the droplet, then there:
sudo mv data-test.rifugiohermada.it /etc/nginx/sites-available/
sudo ln -s /etc/nginx/sites-available/data-test.rifugiohermada.it /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d data-test.rifugiohermada.it   # choose the HTTP → HTTPS redirect
```

If certbot fails with NXDOMAIN, the DNS record has not propagated yet: wait
and retry.

### 6. GitHub environment

```bash
gh api -X PUT repos/samu9/hermadata/environments/test
for kv in DEPLOY_DIR=/opt/hermadata-test BACKEND_PORT=8889 \
          AWS_PROFILE=hermadata-test WWW_DIR=/var/www/hermadata-test \
          MEM_LIMIT=256m BACKEND_URL=https://data-test.rifugiohermada.it/api; do
  gh variable set "${kv%%=*}" --env test --body "${kv#*=}"
done
```

The SSH secrets (`SSH_PRIVATE_KEY`, `REMOTE_HOST`, `REMOTE_USER`) are
repository-level. Optionally add a required reviewer to `prod` (Settings →
Environments → prod), so a prod deploy needs an explicit approval.

### 7. First deploy and data

```bash
gh workflow run deploy-docker.yml -f stage=test -f component=both
```

The migrations create the schema (and the comuni, provinces and structures).
Then load the reference data and create the first super user. From your
machine, in the repository root:

```bash
ssh cs@46.101.131.74 'cd /opt/hermadata-test && docker compose run --rm -T backend sync-initial-data'
ssh cs@46.101.131.74 'cd /opt/hermadata-test && docker compose run --rm -T backend python -' \
  < backend/create_test_user.py
```

`create_test_user.py` creates `admin@hermadata.com` with a random password and
prints it; pass `--email` / `--password` after `python -` to choose them.
Change the password after the first login.

To test with realistic data instead, restore a prod dump into
`hermadata_test` and anonymise the adopters' personal data first. The
documents and images would point to keys in the prod buckets: copy them into
the test buckets with `aws s3 sync`, or accept that they are missing.

## Day to day

Run these from the stage's `DEPLOY_DIR`:

```bash
docker compose ps                       # status and health
docker compose logs -f --tail 100       # logs
docker compose restart                  # restart
docker compose run --rm -T backend alembic current
docker compose run --rm -T backend sync-initial-data
```

**Rollback:** re-run the workflow from the older commit (Actions → Deploy
(Docker) → "Use workflow from" a tag such as `prod-be-20261216-101500`). It
does not roll back migrations. To only switch the running image, set
`IMAGE_TAG=<old sha>` in `.env` and run `docker compose up -d`.

## Prod migration from pm2 (done 2026-12-16)

Prod ran on pm2 from `/opt/hermadata` (deployed by `deploy.yml`). It was
moved without downtime: the container started on 8890 next to pm2 on 8888,
was checked, then the nginx upstream was switched to 8890 and pm2 stopped.

Left to do once prod has been stable for a while:

- `pm2 delete hermadata-backend && pm2 save` on the droplet, and archive
  `/opt/hermadata`
- delete `.github/workflows/deploy.yml` and `ecosystem.config.js`. Until then
  **do not run the "Deploy" workflow**: it would reinstall and restart the
  pm2 app.
