"""权限负向校验：supply_chain 账号查询增长域专属表应被拒绝。

项目根目录执行 uv run python -m app.identity.check_permission。
"""
from contextlib import AsyncExitStack

from sqlalchemy import text

from app.identity.repositories.identity import IdentityPGRepo
from app.identity.services.credential import DorisCredentialCipher
from app.identity.services.identity import IdentityService
from app.shared.async_runtime import run_async
from app.shared.clients.doris_client_manager import DorisQueryClientRegistry
from app.shared.clients.postgres_client_manager import PostgresClientManager
from app.shared.config.app_config import cfg
from app.shared.database.base import AuthBase


async def main() -> None:
    async with AsyncExitStack() as stack:
        auth = PostgresClientManager(cfg.auth_postgresql, AuthBase)
        stack.push_async_callback(auth.close)
        doris = DorisQueryClientRegistry(cfg.doris)
        stack.push_async_callback(doris.close)
        cipher = DorisCredentialCipher(
            cfg.doris_credentials.encryption_key.get_secret_value()
        )
        async with auth.session() as session:
            repo = IdentityPGRepo(session)
            principal = await IdentityService(repo).get_query_principal(3, cipher)

        client = doris.get_or_create(
            principal.role_name, principal.query_user, principal.password
        )
        async with client.engine.connect() as connection:
            count = await connection.scalar(
                text("SELECT COUNT(*) FROM dwd_trade_delivery_di")
            )
            print(f"本域表 dwd_trade_delivery_di：{count} 行（有权限）")
            try:
                await connection.scalar(
                    text("SELECT COUNT(*) FROM dwd_traffic_page_view_di")
                )
                print("越权查询竟然成功了，权限没有配对")
            except Exception as exc:
                print(
                    f"越权表 dwd_traffic_page_view_di：被拒绝"
                    f"（{type(exc).__name__}）"
                )


run_async(main())
