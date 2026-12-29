# Hosting on Render + Supabase (free plans)

The AWS account that hosted the backend was closed in December 2026. The
backend now runs on Render's free plan, with its data in Supabase:

| Part | Before (AWS) | Now |
| --- | --- | --- |
| FastAPI backend | EC2 + Docker + Nginx | Render free web service (Docker) |
| PostgreSQL | RDS | Supabase Postgres |
| CV files | Private S3 bucket | Private Supabase Storage bucket (S3-compatible) |
| HTTPS + domain | Nginx + certificate on EC2 | Render, for `api.tshimbiluniportfolio.tech` |
| Frontend | Render | Render (unchanged) |

## Free plan limits to know

- Render free web services sleep after 15 minutes without traffic and take
  about a minute to wake. The daily sync job allows for this.
- Supabase free projects pause after a week without activity. The daily sync
  job writes to the database, which keeps the project active.
- Supabase free: 500 MB database, 1 GB file storage.

## Set up

1. **Supabase project.** Create a project (region: Frankfurt, `eu-central-1`).
   Save the database password.
2. **Database URL.** In Connect, copy the *Session pooler* string (IPv4; Render
   has no IPv6) and turn it into the asyncpg form:
   `postgresql+asyncpg://postgres.<ref>:<password>@<pooler-host>:5432/postgres?ssl=require`
   Do not use the transaction pooler (port 6543): asyncpg's prepared
   statements do not work through it.
3. **Storage.** Create a private bucket named `portfolio-cv`. In
   Storage > Settings, enable the S3 connection and create an access key.
   Note the endpoint (`https://<ref>.supabase.co/storage/v1/s3`) and region.
   Upload the public CV to `cv/public/tshimbiluni-nedambale-cv.pdf`.
4. **Render.** New > Blueprint, pick this repository; Render reads
   `render.yaml`. Enter the values marked `sync: false`:
   `DATABASE_URL`, `OPENAI_API_KEY`, `GITHUB_TOKEN`, `GITHUB_SYNC_TOKEN`
   (a new random secret), `S3_ENDPOINT_URL`, `AWS_REGION` (the Supabase
   storage region), `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`.
   Migrations run on start because `RUN_MIGRATIONS_ON_START=true`.
5. **Domain.** In the Render service, add the custom domain
   `api.tshimbiluniportfolio.tech`, then change its DNS record at the domain
   registrar to the CNAME Render shows. Render issues the HTTPS certificate.
6. **Sync job.** Set the GitHub repository secret `PORTFOLIO_SYNC_TOKEN` to the
   same value as `GITHUB_SYNC_TOKEN`, then run *Sync GitHub Data* by hand once.

## Visitor IPs for chat limits

There is no Nginx on Render, so `CLIENT_IP_HEADER=x-forwarded-for` makes the
chat rate limiter read `X-Forwarded-For`. Render runs behind several proxies,
so the right-most entry is a proxy, not the visitor. `CLIENT_IP_FORWARDED_HOPS=0`
uses the left-most entry, which Render reports as the visitor; a visitor can
set that entry themselves, but the global daily cap still bounds OpenAI spend.
Once live, compare the logged addresses with your own IP and, if Render adds a
fixed number of proxies after the visitor, switch to that number instead.

## Cold starts and the frontend

The frontend waits up to 90 seconds for an API answer (`VITE_API_TIMEOUT`), so
the first request after the free server has slept still succeeds.
