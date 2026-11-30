# 文件：app/identity/api/dependencies.py
"""身份模块的 FastAPI 依赖：组装业务服务、通过 X-User-ID 选择当前用户。

模块职责：从全局资源组装 IdentityService 并管理会话生命周期，把请求头
变成 User 对象。仅 api 路由层使用，services、repositories 不引入本文件。
"""

from typing import Annotated, AsyncIterator

from fastapi import Depends, Header

from app.dependencies import WebResourcesDep
from app.identity.errors import UserSelectionRequiredError
from app.identity.models.account import User
from app.identity.repositories.identity import IdentityPGRepo
from app.identity.services.identity import IdentityService



# todo 获取的 router => service => service/identity.py

async def get_identity_service(
    resources: WebResourcesDep,
) -> AsyncIterator[IdentityService]:
    """开会话并组装 IdentityService，请求结束由 FastAPI 自动关会话。

    同一请求内 FastAPI 会缓存依赖结果：路由和 _get_current_user 注入的
    是同一个 service 实例，一个请求只开一次会话。
    """
    # 提示：async with 开会话 → yield IdentityService(IdentityPGRepo(session))；
    #       yield 之后的代码在响应完成后执行，会话开关全交给 FastAPI
    async with resources.auth.session() as session:
        # session 传入到 IdentityPGRepo ->  crud 我们不需要管session的关闭!
        yield IdentityService(IdentityPGRepo(session))
    # session关闭


# 依赖别名：接口签名写 service: IdentityServiceDep 即可拿到装配好的业务服务
IdentityServiceDep = Annotated[IdentityService, Depends(get_identity_service)]



"""
依赖管理: 
   1. router位置代码更简洁
   2. 统一管理 dependencies.py 
   3. 依赖传递  CurrentUserDep -> IdentityServiceDep
   4. 周期管理  使用完毕需要释放的对象可以直接写成 with结构..
"""


# todo 前端传递了user_id [请求头  X-User-ID = 1 ] -> User  service.get_user_or_raise(user_id)
async def _get_current_user(
    service: IdentityServiceDep,
    # 没带请求头时为 None，交给函数体抛 401；gt=0 把 0 和负数拦在参数校验层（422）
    user_id: Annotated[int | None, Header(alias="X-User-ID", gt=0)] = None

    #   router的函数 / 注入依赖的函数 ( 简化参数接收  ?name=张三  fastapi ->  name:str -> 函数  || 注入原始(http)的数据对象  request:Request ,user_id : Header   backgroundTasks Cookie
        #
        # # 依赖别名：接口签名写 service: IdentityServiceDep 即可拿到装配好的业务服务
        # IdentityServiceDep = Annotated[IdentityService, Depends(get_identity_service)]
        #
        #
        # # todo 前端传递了user_id [请求头  X-User-ID = 1 ] -> User  service.get_user_or_raise(user_id)
        # async def _get_current_user(
        #     service: IdentityServiceDep,
        #     # 没带请求头时为 None，交给函数体抛 401；gt=0 把 0 和负数拦在参数校验层（422）
        #     user_id: Annotated[int | None,  )

) -> User:
    """根据 X-User-ID 读取用户，缺少 ID 或用户不存在时抛出异常。"""
    # 提示：缺头 → 抛 401；存在性校验（不存在抛 401）收在 service 里，依赖层不直调仓储
    if not user_id:
        raise UserSelectionRequiredError(detail="本次没有在请求头中传入user_id无法进行用户解析!")

    user = await  service.get_user_or_raise(user_id)
    return user


# 依赖别名，接口直接声明 user: CurrentUserDep 即可自动完成身份读取+校验
CurrentUserDep = Annotated[User, Depends(_get_current_user)]