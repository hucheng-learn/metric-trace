# 文件：app/runtime.py
"""Web 进程资源所有权与启动装配；每次 lifespan 创建独立实例。"""

from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI
from loguru import logger

from app.shared.clients.postgres_client_manager import PostgresClientManager
from app.shared.config.app_config import cfg
from app.shared.database.base import AuthBase, MetaBase


@dataclass(frozen=True, slots=True)
class WebResources:
    """仅供启动入口和 HTTP 依赖组装使用，不传入业务服务。"""

    # 字段只是声明，值在 _create_resources 里 WebResources(auth=auth) 传入
    # 装初始化后的数据
    # pgsql=> auth库
    auth : PostgresClientManager
    # metadata : PostgresClientManager


def _create_resources(stack: AsyncExitStack) -> WebResources:
    """构造资源后立即注册清理，联网初始化由 lifespan 执行。"""
    # 提示：构造 PostgresClientManager → push_async_callback 登记 close → 返回 WebResources
    # 14个初始化
    # 统一初始化的位置
    # 参数1: auth_postgresql / app_config  auth相关的配置
    # 参数2: PostgresClientManager 提供了一个init_tables功能可以根据实体类初始化表! auth库下两个表!
    auth:PostgresClientManager = PostgresClientManager(cfg.auth_postgresql,AuthBase)
    # metadata:PostgresClientManager = PostgresClientManager(cfg.meta_postgresql,MetaBase)

    # AsyncExitStack 异步栈,可以存储关闭要回调的函数! 自动调用可以实现批量的释放
    # 栈 -> 内容 ->  栈停止 -> 先进后出的思路 -> 内容 实现批量释放
    stack.push_async_callback(auth.close)

    web_resource = WebResources(auth=auth)
    return web_resource


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时创建资源，失败及退出时逆序清理，避免应用实例之间共享连接。"""
    # 提示：AsyncExitStack 里造资源 → init_tables 建表 → 挂 app.state.resources
    #       → yield → finally 里删除；退出清理由栈负责
    # 位置 -> 初始化资源

    async with AsyncExitStack() as stack:  # 释放我们初始化的14个资源!  14个资源 -> stack ->  释放

        web_resource: WebResources  = _create_resources(stack)
        await web_resource.auth.init_tables()
        # 数据装到共享域! 所有fastapi的机制都可以获取  1. router接口 2. depends
        app.state.resources = web_resource
        logger.info(f"项目启动,并且完成所有资源的初始化工作!!")

        try:
            yield  # 正在运行fastapi项目 持久的过程 1分 1年
        finally:
            # 退出时摘掉，避免应用实例之间复用旧对象
            # 资源释放
            del app.state.resources

    #  stack . 回到函数 . close()















