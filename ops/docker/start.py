"""Start the containerized controller with PostgreSQL or fail closed."""
import os
import secrets
import sys

from backend.postgres import StorageError, read_dsn_file


def main():
    path = os.environ.get('KUBERWEAVER_DATABASE_URL_FILE')
    if not path:
        raise SystemExit('A private PostgreSQL connection file is required.')
    try:
        read_dsn_file(path)
    except StorageError as error:
        raise SystemExit(str(error)) from None
    os.umask(0o077)
    os.environ['KUBERWEAVER_ADMIN_PASSWORD'] = secrets.token_urlsafe(32)
    os.execv(sys.executable, (sys.executable, '-m', 'uvicorn', 'backend.app:app',
                              '--host', '0.0.0.0', '--port', '8088', '--no-proxy-headers'))


if __name__ == '__main__':
    main()
