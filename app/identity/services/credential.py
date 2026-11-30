# 文件：app/identity/services/credential.py
"""Doris 查询密码的加密与解密。"""

from cryptography.fernet import Fernet, InvalidToken

from app.identity.errors import DorisCredentialError


# todo 给一个明文密码 -> 加密   给一个密文密码 -> 解密   <- users -> id -> doris_role_name ->  另一张表 -> doris账号信息  密码 密文 -> 解密
#                                           加密   <- 导入假数据 bootstraps_user.py
class DorisCredentialCipher:
    """使用 Fernet 加密与解密 Doris 查询密码。"""

    # Fernet 加密和解密工具!  加密和解密类型是对称性!  加密工具都需要一个[秘钥]!

    # 准备秘钥: 44位的ascii字符串 uv run python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
    # 加密   密文 =  encrypt(原密码(不是标准的ascii字符串) -> encode("utf-8") -> bytes) -> bytes  -> decode("ascii")
    # 解密   明文 =  decrypt(密文 -> encode("ascii") -> bytes) -> bytes -> decode("utf-8")


    # Base64 是一种加密工具  编码工具 -> 任何字节内容 -> 转成ascii字符串 ->  web  后端 -> 图片 -> Base64 -> 前端   agent 大模型(多模态模型)  - 图片 -   模型


    def __init__(self, encryption_key: str) -> None:
        """使用 Fernet 密钥初始化凭据加密器。"""
        # 提示：用密钥构造 Fernet；格式非法抛 ValueError，不要在解密时才暴露
        try:
            # 实例化一个加密工具对象 Fernet [加密和解密 对称性 -> 同一个密钥(钥匙)  | 非对称性 -> 不同的密钥(公钥和私钥) ]
            # encryption_key 安全的44位 ascii字符串!
            # 直接传递合法的字符串 内部转化
            # self._fernet = Fernet(encryption_key)
            # 给他提前转好
            #   秘钥(安全的44位ascii)字符串 -> encryption_key.encode("ascii") -> 字节
            self._fernet = Fernet(encryption_key.encode("ascii"))
        except (ValueError,UnicodeEncodeError) as exc:
            # 如果秘钥格式非法,就会抛出ValueError异常!
            raise ValueError(f"{encryption_key}:格式不合法!")


    def encrypt(self, password: str) -> str:
        """加密 Doris 查询密码。"""
        # 提示：空密码直接拒绝；明文 UTF-8 编码后加密，密文按 ASCII 解码成 str
        # 加密  明文 -> 密文

        if not password:
            raise ValueError("密码不能为空!")

        # 进行加密
        #  用户的doris密码 [密码是可以超过ascii范围的] -> password.encode("utf-8") -> 字节 -> 字符串 ascii
        #  赵伟风123 -> 加密 -> 密文 1111aaaaaaa
        encrypted_password = self._fernet.encrypt(password.encode("utf-8")).decode("ascii")
        return encrypted_password




    def decrypt(self, encrypted_password: str) -> str:
        """解密 Doris 查询密码。"""
        # 提示：所有失败情况统一转成 DorisCredentialError，并用 from exc 保留异常链
        # 解密 密文 -> 明文
        password = self._fernet.decrypt(encrypted_password.encode("ascii")).decode("utf-8")
        return password