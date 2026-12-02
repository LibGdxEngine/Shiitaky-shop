# Database snapshot

`db_fixture.json` is a Django `dumpdata` export (natural keys, no contenttypes/permissions) of the local
dev database: store catalog, orders, blog, accounts. Product/blog media lives in `backend/media/`.

Load on the VPS (Postgres), after the stack is up and migrated:

    docker compose exec backend python manage.py migrate
    docker compose cp deploy/data/db_fixture.json backend:/tmp/db_fixture.json
    docker compose exec backend python manage.py loaddata /tmp/db_fixture.json

Use `-f docker-compose.prod.yml` for the production stack. Load into an empty DB (before creating other users).
