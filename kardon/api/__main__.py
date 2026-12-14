from __future__ import annotations

import argparse

import uvicorn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='KARDON backend (FastAPI)')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--reload', action='store_true')
    args = parser.parse_args(argv)
    uvicorn.run(
        'kardon.api.server:app',
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level='info',
    )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
