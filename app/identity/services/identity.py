# 文件：app/identity/services/identity.py
"""读取用户的 Doris 查询凭据。"""

from app.identity import errors
from app.identity.models.account import User
from app.identity.models.doris import DorisQueryIdentity, ResolvedQueryPrincipal
from app.identity.repositories.identity import IdentityPGRepo
from app.identity.services.credential import DorisCredentialCipher
from loguru import logger


class IdentityService:
    """按用户读取查询身份和凭据。"""

    def __init__(self, repo: IdentityPGRepo) -> None:
        """绑定用户和查询身份仓库。"""
        self._repo = repo

    # 单链路的 [ 查询 ]   业务的开端! 自己本身就是开始和结束! 不需要抛异常!
    async def list_users(self) -> list[User]:
        """返回全部已初始化用户。"""
        # 提示：一行透传给仓储——严格分层后路由不再直调 repo，纯读也经业务层
        # 查询持久层
        users: list[User] = await self._repo.list_users()
        logger.info(f"查询用户列表的业务处理,查询结果为:{users}")
        """
          debug        调试日志级别 每行后面都可以添加  [开发 -> 测试 -> 生产 debug一定是关闭]
          info         记录关键节点  开始  流程控制  层次划分  结束 
                    router    service  repo
                   [1]   1       1       1    [1]
          warning      警告 可能发生问题! 或者参数有异常! 但是不影响程序继续进行!    
                       rag -> 前端  -> 文件.pdf -> local_file_path == None  error  ||   local_dir 文件夹 == None 默认值 warning -> 处理 
          error        发生异常打印 , 人为判断异常主动打印! 
                    user -> None -> 业务无进行  if not user:  logger.error()   raise Xx
          exception    发生异常打印 , 捕捉的异常被动打印!
                    try
                        业务代码
                    except Exception as e: 
                        异常处理
                        logger.exception() -> 本质是error | 可以更详细的打印堆栈异常信息!
        """

        return users

    """
       异常就是坏的! 
       异常为了提前终止以及返回信息!!!
       
       业务:  成功  / 失败 
       
       正常业务流程:
            
            router -> service -> 0 失败 1 成功 -> repository
                      成功/失败
                      登录业务  -> User 成功 | None 失败
                         成功: 账号 密码  验证码 其他验证  -> 查询到账号信息
                         失败: 账号 密码  验证码错了 权限不足 账号被禁用
       
       异常快速返回: 认为所有业务只有成功,没有失败! 
           
           router -> service -> 成功 -> repository
                      成功/失败
                      登录业务  -> User 
                         成功: 账号 密码  验证码 其他验证  -> 查询到账号信息
                         失败: 账号 密码  验证码错了 权限不足 账号被禁用
                              raise 账号异常
                              raise 密码异常
                              raise .....
    
    """

    # 查询 -> 后续的动作操作 ->  中间环节的检查! 已经发现问题,没有必要再后续处理! 可以立即返回! (raise 异常)
    # 异常 -> 前端
    async def get_user_or_raise(self, user_id: int) -> User:
        """按 ID 读取用户，不存在时抛业务异常。"""
        # 提示：查仓储 → 查不到抛 UserSelectionRequiredError（401）→ 查到返回
        #       认人统一入口：路由依赖（X-User-ID 选人）和查询凭据共用这一个校验
        # user_id  -> 1 -> User
        user: User =await self._repo.get_user_by_id(user_id)
        logger.info(f"根据用户ID查询用户对象,结果为:{user}")
        if not user:
            # 抛异常
            raise  errors.UserSelectionRequiredError(detail=f"{user_id}用户id对应的user不存在!")
        return user

    # 异常 -> tool <- agent
    async def get_query_principal(
        self, user_id: int, cipher: DorisCredentialCipher
    ) -> ResolvedQueryPrincipal:
        """读取查询身份并解密凭据。"""
        # 提示：先取查询身份，再用 cipher 解密，拼成 ResolvedQueryPrincipal
        # user_id -> users -> role_name -> doris -> role_name 账号 密码  -> 解密 -> ResolvedQueryPrincipal [数据库 | 前端 |]
        identity:DorisQueryIdentity = await self._get_query_identity(user_id)
        return ResolvedQueryPrincipal(
            role_name=identity.role_name,
            query_user=identity.query_user,
            password=cipher.decrypt(identity.encrypted_password)
        )

    async def _get_query_identity(self, user_id: int) -> DorisQueryIdentity:
        """按用户绑定的角色读取查询身份。"""
        # 提示：先用 get_user_or_raise 拿用户（401 校验收在它里面）；
        #       角色没配查询身份抛 QueryPrincipalNotConfiguredError（500）
        # user_id -> users -> role_name -> doris -> role_name 账号 密码
        # 1.用户id获取用户对象
        user: User =await self.get_user_or_raise(user_id)
        identity: DorisQueryIdentity = await self._repo.get_query_identity(user.doris_role_name)
        if not identity:
            logger.error(f"{user_id}对应的角色:{user.doris_role_name}没有对应doris登录平账号")
            raise errors.QueryPrincipalNotConfiguredError(f"{user_id}对应的角色:{user.doris_role_name}没有对应doris登录平账号")
        return identity

