# 文件：app/dependencies.py
"""HTTP 入口读取当前应用资源；业务服务不依赖此模块。"""

from typing import Annotated, cast

from fastapi import Depends, Request

from app.runtime import WebResources


# todo: 返回 web_resources  [app.state.resources]

def get_web_resources(request: Request) -> WebResources:
    """只返回当前应用 lifespan 已初始化的资源。"""
    # 提示：从 request.app.state.resources 取，cast 成 WebResources
    # 存储: runtime.py  -> 周期方法 ->  _create_... -> web_resource -> app [fastapi].state.resources = web_resource   fastapi对象了
    # 获取: 1. fastapi -> app -> app.state.resources
    #      2. 存储到fastapi中state可以在fastapi的任何机制中获取!   1. @router 函数(request:Request) request.state ..  2. depends 函数(request)  request.state.
    #                         resources
    #
    resources = request.app.state.resources  # Any
    return cast(WebResources, resources)


# 依赖注入别名：接口签名写 resources: WebResourcesDep 即可自动注入
# 创建一个依赖注入对象      service -> Depends ->  WebResourcesDep -> router
# Annotated[返回的真实对象类型 , Depends( 创建对象的函数 )]
WebResourcesDep = Annotated[WebResources, Depends(get_web_resources)]


# @router.get() def 函数(  resources :WebResourcesDep)  获取的逻辑 或 实例化的逻辑