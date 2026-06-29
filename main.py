# main.py


import logging
import os
import sys

for key in ['http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass  # python-dotenv 可选依赖


def main():
    import argparse

    from config import config

    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)

    try:
        config.validate()
    except ValueError as e:
        logger.error("配置校验失败: %s", e)
        print(f"\n[错误] 启动失败: {e}\n", file=sys.stderr)
        sys.exit(1)

    parser = argparse.ArgumentParser(description="电商客服 AI 助手")
    parser.add_argument(
        "--mode",
        choices=["web", "cli"],
        default="web",
        help="运行模式: web (Web 服务) 或 cli (命令行交互)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=config.port,
        help=f"Web 服务端口 (默认: {config.port})",
    )
    args = parser.parse_args()

    if args.port != config.port:
        config.port = args.port

    if args.mode == "cli":
        from cli import run as run_cli

        run_cli()
    else:
        from web import run as run_web

        run_web()


if __name__ == "__main__":
    main()
