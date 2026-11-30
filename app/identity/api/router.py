
from fastapi import APIRouter

import app.identity.models.account
from app.identity.api.dependencies import IdentityServiceDep
from app.identity.api.schemas import UserResponse
from app.identity.repositories.identity import IdentityPGRepo
from app.identity.services.identity import IdentityService
from app.identity.models.account import User


# /docs 用户 1 2 3 4 5  工具 1 2 3 4
# prefix="/前缀 | fastapi的统一方法"
router = APIRouter(tags=["用户"])


"""
   path 地址 除了空以外必须使用 / 开头
   description docs接口展示页面添加的接口中文描述
   response_model = 目标返回值类型    类型是单个对象 可以自动转化     response_model = A   代码 B return B
"""

@router.get("",description="获取系统账号用户列表",response_model=list[UserResponse])
async def list_users(identity_service:IdentityServiceDep):

    # dentity_service = IdentityService(IdentityPGRepo())

    users:list[User] =  await identity_service.list_users()

    # 方案1: 最古老的方案  A(x=B.x,j =B.j)  return a
    # 方案2: BaseModel   A(BaseModel)   a =  A.model_validate(默认 dict {x:x,j:j}  | b对象   A from_attributes=True)  return a
    # 方案3: 自动转化 BaseModel+FastAPI能力    A from_attributes=True  ,  response_model=A   代码 b  return b  [自动调用方案2]   前提: 单个目标对象
    return [
        UserResponse.model_validate(user)
        for user in users
    ]



