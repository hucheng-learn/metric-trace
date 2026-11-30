"""身份模块链路自检：项目根目录执行 uv run python -m app.identity.check_identity。"""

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

        # 加密器用的就是 .env 里那把主密钥。
        cipher = DorisCredentialCipher(
            cfg.doris_credentials.encryption_key.get_secret_value()
        )

        async with auth.session() as session:
            repo = IdentityPGRepo(session)

            print("\n预定义用户：")
            for user in await repo.list_users():
                print(f"  {user.id}  {user.username:<13}{user.doris_role_name}")

            # 取 growth 这个用户，走一遍「用户 -> 角色 -> 查询账号」。
            principal = await IdentityService(repo).get_query_principal(2, cipher)
            print("\n解析 user_id = 2：")
            print(f"  角色     {principal.role_name}")
            print(f"  查询账号 {principal.query_user}")
            print(f"  明文密码 {len(principal.password)} 位（解密成功）")

        # 用解密出来的账号真连一次 Doris，权限生效才算通。
        client = doris.get_or_create(
            principal.role_name,
            principal.query_user,
            principal.password,
        )
        async with client.engine.connect() as connection:
            count = await connection.scalar(text("SELECT COUNT(*) FROM dim_date"))
        print(f"\n以 {principal.query_user} 查询 dim_date：{count} 行\n")


run_async(main())
