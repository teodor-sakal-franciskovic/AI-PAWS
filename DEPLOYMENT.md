# Deploying to AWS

One CloudFront distribution serves everything over HTTPS on its `…cloudfront.net` address:

- `/` and every other path: the SvelteKit frontend, from a private S3 bucket
- `/api/...`: the backend on an EC2 instance; CloudFront removes `/api` before forwarding, so `/api/courses/1` reaches the backend as `/courses/1`

The frontend calls the API on its own address (`/api/...`), so no CORS setup is needed. The database is RDS PostgreSQL, and secrets live in AWS Secrets Manager. The backend runs from a clone of this repository: `deploy.sh` pulls the latest code and rebuilds the containers.

Everything is done in the AWS web console, in region **eu-central-1 (Frankfurt)**, and on the server through the console's built-in terminal (Session Manager).

## 1. Security groups (EC2 → Security Groups)

| Name | Inbound rules |
|---|---|
| `ai-paws-api` | HTTP 80, source: the managed prefix list `com.amazonaws.global.cloudfront.origin-facing`, so only CloudFront can reach the server. No SSH. |
| `ai-paws-db` | PostgreSQL 5432 from the security group `ai-paws-api` only |

## 2. Database (RDS → Create database)

- Standard create, **PostgreSQL 16**, template **Free tier** or **Dev/Test**
- Instance `db.t4g.micro`, storage 20 GB gp3 with storage autoscaling up to 100 GB
- Master username `aipaws`, self-managed strong password (RDS doesn't allow `-` in names)
- Public access **No**, security group `ai-paws-db`
- Additional configuration → initial database name `aipaws`, automated backups on

Copy the endpoint once it's available (Connectivity & security tab).

## 3. Secrets (Secrets Manager → Store a new secret → Other type of secret)

The app reads them as `ai-paws-<type>-prod`. It refuses to start if a required value is missing, and the error names it.

| Secret name | Keys |
|---|---|
| `ai-paws-database-prod` | `database_user` = `aipaws`, `database_password`, `database_host` = the RDS endpoint, `database_port` = `5432`, `database_name` = `aipaws` |
| `ai-paws-application-prod` | `secret_key` = a long random string, `algorithm` = `HS256`, `access_token_expire_minutes` = `120` |
| `ai-paws-smtp-prod` | `smtp_server`, `smtp_port`, `smtp_username`, `smtp_password` |
| `ai-paws-anthropic-prod` | `anthropic_api_key`, `llm_name` = `claude-opus-5-5` |

## 4. Server role (IAM → Roles → Create role)

- Trusted entity: AWS service → **EC2**
- Attach **AmazonSSMManagedInstanceCore**
- Inline policy (read the secrets, write the API's logs to CloudWatch):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "secretsmanager:GetSecretValue",
      "Resource": "arn:aws:secretsmanager:eu-central-1:*:secret:ai-paws-*-prod-*"
    },
    {
      "Effect": "Allow",
      "Action": ["logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams"],
      "Resource": "arn:aws:logs:eu-central-1:*:log-group:/ai-paws/api:*"
    }
  ]
}
```

- Name it `ai-paws-ec2`.

## 5. Log group (CloudWatch → Log groups → Create log group)

- Name `/ai-paws/api`, retention **1 month**

## 6. Server (EC2 → Launch instance)

- **Ubuntu Server 24.04 LTS** (x86), `t3.small`, no key pair
- Default VPC, security group `ai-paws-api`, 30 GB gp3
- Advanced details → IAM instance profile `ai-paws-ec2`
- EC2 → Elastic IPs → allocate one and associate it with the instance
- Copy the instance's **Public IPv4 DNS** (`ec2-…eu-central-1.compute.amazonaws.com`); CloudFront uses it in step 9

## 7. First setup on the server

Instance → **Connect** → **Session Manager** → Connect, then:

```bash
sudo su - ubuntu
```

```bash
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update && sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker ubuntu
```

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

```bash
ssh-keygen -t ed25519 -C "ai-paws-ec2" -f ~/.ssh/ai_paws_deploy -N ""
printf 'Host github.com\n  IdentityFile ~/.ssh/ai_paws_deploy\n  IdentitiesOnly yes\n' >> ~/.ssh/config
cat ~/.ssh/ai_paws_deploy.pub
```

Add the printed key in GitHub: repository → Settings → Deploy keys → Add deploy key, **Allow write access** unticked. Then:

```bash
git clone git@github.com:teodor-sakal-franciskovic/AI-PAWS.git ~/AI-PAWS
cd ~/AI-PAWS
git checkout develop
cp backend/.env.prod.example backend/.env.prod
```

`API_DOMAIN=:80` in `backend/.env.prod` makes Caddy serve plain HTTP on port 80, which only CloudFront can reach. Log out and back in so the docker group applies, then deploy:

```bash
exit
```

```bash
sudo su - ubuntu
bash ~/AI-PAWS/deploy.sh
```

## 8. Frontend bucket (S3 → Create bucket)

- Name e.g. `ai-paws-frontend-<something unique>`, region eu-central-1
- Keep **Block all public access** on: only CloudFront reads it

## 9. CloudFront

### Functions (CloudFront → Functions → Create function, then Publish each)

`ai-paws-strip-api`, removes `/api` before the request reaches the backend:

```js
function handler(event) {
    var request = event.request;
    request.uri = request.uri.replace(/^\/api/, '') || '/';
    return request;
}
```

`ai-paws-spa`, sends every path that isn't a file to the frontend's `index.html`:

```js
function handler(event) {
    var request = event.request;
    if (request.uri.indexOf('.') === -1) {
        request.uri = '/index.html';
    }
    return request;
}
```

Don't use CloudFront's custom error responses for the frontend's routing: they apply to the API too, and would replace the API's error responses with `index.html`.

### Distribution (CloudFront → Create distribution)

1. Origin: the S3 bucket, origin access **Origin access control settings** (create a new OAC). After creating the distribution, copy the bucket policy CloudFront offers into the bucket (S3 → bucket → Permissions → Bucket policy).
2. Default behavior: viewer protocol **Redirect HTTP to HTTPS**, cache policy **CachingOptimized**, function associations → viewer request → CloudFront Functions → `ai-paws-spa`.
3. Default root object `index.html`. Web Application Firewall: do not enable.
4. After creation → Origins → Create origin: the EC2 Public IPv4 DNS from step 6, protocol **HTTP only**, port 80.
5. Behaviors → Create behavior:
   - Path pattern `/api/*`, origin: the EC2 origin
   - Viewer protocol **Redirect HTTP to HTTPS**
   - Allowed methods **GET, HEAD, OPTIONS, PUT, POST, PATCH, DELETE**
   - Cache policy **CachingDisabled**, origin request policy **AllViewerExceptHostHeader**
   - Function associations → viewer request → CloudFront Functions → `ai-paws-strip-api`

Wait until the distribution is deployed, then check `https://<id>.cloudfront.net/api/health`: it should return JSON with `"environment": "prod"` and `"use_aws_secrets": true`.

## 10. Frontend build and upload

Build the SvelteKit app with its API base URL set to `/api`, then upload the contents of its build folder to the bucket (S3 → bucket → Upload). After each upload, invalidate the cache: CloudFront → distribution → Invalidations → Create invalidation → `/*`.

## Every later backend deployment

Push to the deployed branch, then in the console terminal:

```bash
sudo su - ubuntu
bash ~/AI-PAWS/deploy.sh
```

It pulls, rebuilds, restarts, and waits until the API is healthy; if it isn't within 5 minutes, it prints the API's last log lines. Migrations run automatically on start.

## Logs

- **In the AWS console:** CloudWatch → Log groups → `/ai-paws/api` → **Search all log streams**, or **Logs Insights** for queries. Kept for 1 month.
- **On the server:**

```bash
cd ~/AI-PAWS/backend
docker compose -f docker-compose.prod.yml logs -f --tail 200 ai-paws
```

## Database access

The database isn't reachable from the internet. Open an encrypted tunnel through the server with Session Manager, then connect any client (pgAdmin, DBeaver, psql) to `localhost:5433`.

One-time setup on your computer: the AWS CLI, signed in to this account, and the **Session Manager plugin** for the AWS CLI. Then, with the instance ID from EC2 → Instances and the RDS endpoint:

```bash
aws ssm start-session --region eu-central-1 --target <instance-id> --document-name AWS-StartPortForwardingSessionToRemoteHost --parameters host=<rds-endpoint>,portNumber=5432,localPortNumber=5433
```

Keep it running while you work. Connect with host `localhost`, port `5433`, database `aipaws`, user `aipaws` and the password from the `ai-paws-database-prod` secret.

For a quick query on the server itself:

```bash
docker run --rm -it postgres:16 psql "host=<rds-endpoint> dbname=aipaws user=aipaws sslmode=require"
```

## Other useful commands on the server

```bash
cd ~/AI-PAWS/backend
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml restart ai-paws
```

## Notes

- CloudFront waits at most 30 seconds for the backend to start answering a request. Uploads return immediately (grading runs in the background), so this only matters for unusually slow requests.
- The hop from CloudFront to the server is plain HTTP. To encrypt it later, give the server a domain (set `API_DOMAIN` to it, open port 443 to CloudFront, and switch the EC2 origin to HTTPS).
