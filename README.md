# On-Premises → AWS Migration Demo App

A **monolithic Flask application** built for teaching cloud migration concepts.
Students explore a realistic on-premises workload and then follow a step-by-step guide
to migrate each component to AWS.

---

## What This App Demonstrates

| Component | On-Premises (this app) | AWS Migration Target |
|-----------|------------------------|----------------------|
| Database | SQLite (file on disk) | Amazon RDS/EC2 (PostgreSQL / MySQL) |
| File storage | Local `uploads/` folder | Amazon S3 |
| Compute | Single server / bare-metal | EC2 / Elastic Beanstalk / ECS |
| Secrets | Hardcoded / env vars | AWS Secrets Manager |
| Networking | Direct IP / port | VPC, ALB, Security Groups |
| Deployment | Manual SSH | CI/CD / Elastic Beanstalk / ECS |

---

## Application Features

- **Users** — CRUD via REST API (`/api/users`)
- **Products** — Product catalogue with price & stock (`/api/products`)
- **Notes** — Simple notes optionally linked to a user (`/api/notes`)
- **Files** — Upload, download, delete files (`/api/files`)
- **Dashboard** — Live counts, architecture comparison
- **Health Check** — `GET /health` returns service status

---

## Project Structure

```
migrationApp/
├── app.py              # Flask application + all routes (monolithic)
├── config.py           # Configuration (env-driven, migration-annotated)
├── models.py           # SQLAlchemy models (User, Product, Note, FileRecord)
├── requirements.txt    # Python dependencies
├── uploads/            # ON-PREM: local file storage  →  AWS: S3
├── app.db              # ON-PREM: SQLite database      →  AWS: RDS (auto-created)
├── templates/
│   ├── base.html       # Shared layout (navbar, migration banner)
│   ├── index.html      # Dashboard
│   ├── users.html      # Users CRUD UI
│   ├── products.html   # Products CRUD UI
│   ├── notes.html      # Notes CRUD UI
│   └── files.html      # File upload UI
└── static/
    └── style.css
```

---

## Local Setup (On-Premises Simulation)

### Prerequisites
- Python 3.9+
- pip

### Install & Run

```bash
# 1. Clone / copy the project
cd migrationApp

# 2. Create a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the application
python app.py
```

Open **http://localhost:5000** in your browser.

The SQLite database (`app.db`) and the `uploads/` folder are created automatically.

---

## REST API Reference

All endpoints return JSON. Send `Content-Type: application/json` for POST/PUT bodies.

### Health
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service health + storage/db info |

### Users `/api/users`
| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| GET | `/api/users` | — | List all users |
| GET | `/api/users/<id>` | — | Get one user |
| POST | `/api/users` | `{name, email, role?}` | Create user |
| PUT | `/api/users/<id>` | `{name?, email?, role?}` | Update user |
| DELETE | `/api/users/<id>` | — | Delete user |

### Products `/api/products`
| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| GET | `/api/products` | — | List all products |
| GET | `/api/products/<id>` | — | Get one product |
| POST | `/api/products` | `{name, price, description?, stock?, category?}` | Create |
| PUT | `/api/products/<id>` | any fields | Update |
| DELETE | `/api/products/<id>` | — | Delete |

### Notes `/api/notes`
| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| GET | `/api/notes` | — | List all notes |
| GET | `/api/notes/<id>` | — | Get one note |
| POST | `/api/notes` | `{title, content, user_id?}` | Create |
| PUT | `/api/notes/<id>` | `{title?, content?}` | Update |
| DELETE | `/api/notes/<id>` | — | Delete |

### Files `/api/files`
| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| GET | `/api/files` | — | List all file records |
| POST | `/api/files/upload` | `multipart/form-data: file` | Upload a file |
| GET | `/api/files/<id>/download` | — | Download a file |
| DELETE | `/api/files/<id>` | — | Delete file + record |

---

## AWS Migration Guide

### Overview

The migration follows the **Lift & Shift → Re-platform** strategy:
1. **Lift & Shift** — deploy the same code on an EC2 instance.
2. **Re-platform (database)** — replace SQLite with Amazon RDS/EC2 with postgres.
3. **Re-platform (storage)** — replace local disk with Amazon S3.
4. **Secure** — move secrets to AWS Secrets Manager, add IAM roles.

---

### Step 1 — Lift & Shift to EC2

Deploy the identical application to an EC2 instance without code changes.

```bash
# On EC2 (Amazon Linux 2023 / Ubuntu)
sudo yum install -y python3 python3-pip git     # Amazon Linux
# or: sudo apt install -y python3 python3-pip git  # Ubuntu

git clone <your-repo> migrationApp
cd migrationApp
pip3 install -r requirements.txt
python3 app.py
```

**AWS resources needed:**
- EC2 instance (t3.micro for demo)
- Security Group: allow inbound TCP 5000 (or 80 via nginx proxy)
- Elastic IP (optional, for stable address)

**What changes:** The app now runs in AWS, but still uses SQLite + local disk.
**What to discuss:** Single point of failure, no auto-scaling, data lost on instance termination.

---

### Step 2 — Migrate Database to Amazon RDS/EC2 with PostgreSQL

**Why:** SQLite is not suitable for multi-instance deployments.
Amazon RDS provides managed PostgreSQL/MySQL with backups, Multi-AZ, and read replicas.

#### 2a. Create an RDS Instance

```
AWS Console → RDS → Create database
  Engine: PostgreSQL (or MySQL)
  Template: Free tier / Dev/Test
  DB identifier: migration-demo-db
  Master username: dbadmin
  Master password: <generate strong password>
  VPC: same VPC as EC2
  Security Group: allow inbound 5432 from EC2 security group only
```

#### 2b. Install the database driver

```bash
# PostgreSQL
pip install psycopg2-binary

# MySQL
pip install PyMySQL
```

Add to `requirements.txt`:
```
psycopg2-binary==2.9.9   # PostgreSQL
# or: PyMySQL==1.1.1     # MySQL
```

#### 2c. Update the connection string

Set the environment variable on your EC2 instance (or Elastic Beanstalk config):

```bash
# PostgreSQL
export DATABASE_URL="postgresql://dbadmin:<password>@<rds-endpoint>:5432/migrationdemo"

# MySQL
export DATABASE_URL="mysql+pymysql://dbadmin:<password>@<rds-endpoint>:3306/migrationdemo"
```

**No code changes needed** — `config.py` already reads `DATABASE_URL` from the environment.
Flask-SQLAlchemy handles both SQLite and PostgreSQL/MySQL through the same ORM layer.

#### 2d. Migrate existing data (optional)

```bash
# Export from SQLite
sqlite3 app.db .dump > dump.sql

# Import to RDS via psql / mysql client
psql $DATABASE_URL < dump.sql
```

**What changes:** Database now lives in RDS; app is stateless with respect to data.
**What to discuss:** Connection pooling, read replicas for scaling, automated backups.

---

### Step 3 — Migrate File Storage to Amazon S3

**Why:** Files on the local disk are lost when the instance is replaced or scaled.
S3 provides durable, scalable object storage accessible from any instance.

#### 3a. Create an S3 Bucket

```
AWS Console → S3 → Create bucket
  Bucket name: migration-demo-uploads-<account-id>
  Region: same as EC2/RDS
  Block all public access: ON (use pre-signed URLs instead)
```

#### 3b. Attach an IAM Role to EC2

```
AWS Console → IAM → Roles → Create role
  Trusted entity: EC2
  Permissions: AmazonS3FullAccess (or a custom policy scoped to your bucket)

Attach the role to your EC2 instance:
  EC2 → Instance → Actions → Security → Modify IAM Role
```

#### 3c. Install boto3

```bash
pip install boto3
```

Add to `requirements.txt`:
```
boto3==1.34.0
```

#### 3d. Swap the upload/download logic in `app.py`

Replace the **upload** section:

```python
# BEFORE (on-prem) — in upload_file()
save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
file.save(save_path)
file_size = os.path.getsize(save_path)

# AFTER (AWS S3)
import boto3
s3 = boto3.client('s3')
S3_BUCKET = os.environ['S3_BUCKET']

file.seek(0, 2); file_size = file.tell(); file.seek(0)
s3.upload_fileobj(file, S3_BUCKET, unique_name,
                  ExtraArgs={'ContentType': file.content_type})
save_path = unique_name   # store S3 key instead of local path
```

Replace the **download** section:

```python
# BEFORE (on-prem) — in download_file()
return send_from_directory(
    os.path.abspath(app.config['UPLOAD_FOLDER']),
    record.filename,
    as_attachment=True,
    download_name=record.original_name,
)

# AFTER (AWS S3) — generate a pre-signed URL (valid 60 seconds)
url = s3.generate_presigned_url(
    'get_object',
    Params={'Bucket': S3_BUCKET, 'Key': record.filename,
            'ResponseContentDisposition': f'attachment; filename="{record.original_name}"'},
    ExpiresIn=60,
)
return redirect(url)
```

Replace the **delete** section:

```python
# BEFORE (on-prem)
os.remove(record.storage_path)

# AFTER (AWS S3)
s3.delete_object(Bucket=S3_BUCKET, Key=record.filename)
```

**Set the environment variable:**
```bash
export S3_BUCKET="migration-demo-uploads-<account-id>"
```

**What changes:** Files now live in S3; the app is fully stateless.
**What to discuss:** Pre-signed URLs vs public access, lifecycle policies, versioning, CloudFront CDN.

---

### Step 4 — Secure Secrets with AWS Secrets Manager

**Why:** Environment variables on EC2 can be read by anyone with shell access.
Secrets Manager stores credentials encrypted and rotates them automatically.

```python
import boto3, json

def get_secret(secret_name):
    client = boto3.client('secretsmanager', region_name='us-east-1')
    response = client.get_secret_value(SecretId=secret_name)
    return json.loads(response['SecretString'])

# In config.py / app startup:
secrets = get_secret('migration-demo/db')
DATABASE_URL = (
    f"postgresql://{secrets['username']}:{secrets['password']}"
    f"@{secrets['host']}:{secrets['port']}/{secrets['dbname']}"
)
```

---

### Step 5 — Auto-Scaling with Elastic Beanstalk (optional)

Elastic Beanstalk deploys the same Flask app with zero code changes, adds a load
balancer, and enables auto-scaling.

```bash
pip install awsebcli

eb init migration-demo --platform python-3.11 --region us-east-1
eb create migration-demo-env
eb setenv DATABASE_URL="postgresql://..." S3_BUCKET="..." SECRET_KEY="..."
eb deploy
```

**Elastic Beanstalk handles:** EC2 provisioning, Load Balancer, Auto Scaling Group,
CloudWatch monitoring, rolling deployments.

---

## Architecture Diagrams

### On-Premises (this app)

```
Browser
  │
  ▼
┌─────────────────────────────────┐
│  Single Server / VM             │
│                                 │
│  Flask App (app.py)             │
│       │                         │
│       ├── SQLite (app.db)       │
│       │   └── users             │
│       │   └── products          │
│       │   └── notes             │
│       │   └── file_records      │
│       │                         │
│       └── uploads/              │
│           └── file1.pdf         │
│           └── image.png         │
└─────────────────────────────────┘
```

### AWS Target Architecture

```
Internet
  │
  ▼
Route 53 (DNS)
  │
  ▼
Application Load Balancer
  │
  ├── EC2 Instance 1 (Flask)  ─┐
  ├── EC2 Instance 2 (Flask)  ─┤─── Amazon RDS (PostgreSQL)
  └── EC2 Instance 3 (Flask)  ─┘         (Multi-AZ)
          │
          ▼
    Amazon S3
    (file uploads)
          │
    CloudFront CDN
    (optional, for fast downloads)

Secrets Manager  ←  all instances fetch DB credentials
IAM Roles        ←  grant S3 / Secrets Manager access (no keys in code)
VPC              ←  private subnets for RDS, public for ALB
```

---

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | `dev-secret-key-…` | Flask session secret |
| `DATABASE_URL` | `sqlite:///app.db` | DB connection string |
| `UPLOAD_FOLDER` | `uploads` | Local upload directory (on-prem only) |
| `S3_BUCKET` | — | S3 bucket name (AWS only) |
| `AWS_DEFAULT_REGION` | — | AWS region (set automatically on EC2) |

---

## Teaching Checklist

Use this checklist as a class exercise:

- [ ] Run the app locally and explore all features
- [ ] Identify what happens to uploaded files if you restart the app
- [ ] Identify what happens to the database if you delete `app.db`
- [ ] Deploy to EC2 (Lift & Shift) — does anything break?
- [ ] Create an RDS instance and point `DATABASE_URL` to it
- [ ] Create an S3 bucket and update the upload/download code
- [ ] Add an IAM role so the app can access S3 without access keys
- [ ] Store the DB password in Secrets Manager
- [ ] Enable RDS Multi-AZ and explain what it protects against
- [ ] Set up EC2 with auto-scaling (min 2, max 4 instances)
- [ ] Test: upload a file on instance 1, verify it's accessible from instance 2

---

## License

MIT — free to use for educational purposes.
# flask-migration-app
