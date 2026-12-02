"""
Redis 租约锁最小演示：模拟 80 秒导入（TTL 60 秒），靠后台续租维持锁。

我们平时写 redis.get/set 是直接操作 key-value；redis.asyncio.lock.Lock 把
生成 token、抢锁、续租、比对 token 释放这些动作都封装好了，底层还是 SET/EXPIRE/Lua，
不用自己手写。acquire/extend/release 各自发什么命令、blocking 参数什么区别，
见正文「核心设计要点」和下面的逐行注释。
"""
import asyncio
from redis.asyncio import Redis
from redis.asyncio.lock import Lock

# 配置，和业务代码保持一致
LOCK_KEY = "demo:import:lock"
LOCK_TTL = 60        # 锁租约有效期 60秒，底层对应EX 60，key60秒后自动过期
RENEW_INTERVAL = 20  # 每20秒执行一次续租，要小于LOCK_TTL，防止还没续租锁就过期

async def renew_task(lock: Lock):
    """
    后台续租协程：循环重置锁的过期时间
    为什么单独开协程：业务主线程在跑导入逻辑，不能停下来去刷新过期时间，交给后台任务持续维护锁
    """
    while True:
        await asyncio.sleep(RENEW_INTERVAL)
        # extend：续租接口，底层更新key的过期时间
        # replace_ttl=True：直接把TTL重置为60秒，不是在剩余时间基础上累加
        await lock.extend(LOCK_TTL, replace_ttl=True)
        print("续租完成，锁TTL重置为", LOCK_TTL, "s")

async def long_time_business():
    """模拟慢任务：导入耗时80秒，超过锁原始60秒的TTL
    如果没有续租，60s的时候锁就自动过期，其他进程可以抢锁，并发冲突
    """
    print("开始执行导入业务，预计耗时80s")
    for step in range(8):
        await asyncio.sleep(10)
        print("业务进行中，已运行", (step+1)*10, " s")
    print("导入业务执行完毕")

async def main():
    # 创建redis异步客户端，就是普通的redis连接，get/set也能用这个实例
    # 连接远程教学 Redis；实例禁用了 CONFIG/MODULE 挡挖矿，业务读写不受影响
    redis = Redis.from_url("redis://127.0.0.1:16379")

    # 实例化锁对象：只是定义锁，【这里还没有去redis抢锁】！
    # Lock只是本地的对象，acquire()才是真正发命令到redis抢占锁
    lock: Lock = redis.lock(
        LOCK_KEY,
        timeout=LOCK_TTL,       # 锁的租约TTL，抢到之后key多久自动过期
        blocking=False,         # 核心：抢不到锁立刻返回False，不阻塞、不循环重试
        thread_local=False      # 关闭线程隔离，异步协程场景必须关掉，不然锁状态错乱
    )

    # 尝试抢占锁，真正向redis发送 SET key token NX EX 60 命令
    # blocking=False模式：锁被占用，马上返回False，代码继续往下走，不会卡在这
    # blocking=True模式：锁被占用，这里会循环重试，代码停在这里阻塞等待，直到拿到锁或者超时
    is_get_lock = await lock.acquire()
    if not is_get_lock:
        raise RuntimeError("锁已占用，已有导入任务正在运行")

    try:
        # TaskGroup：组内任一任务抛错，自动取消其余任务（续租断连 → 导入跟着停）
        async with asyncio.TaskGroup() as tg:
            renewal = tg.create_task(renew_task(lock))
            try:
                await long_time_business()
            finally:
                # 业务结束先 cancel 续租：它是 while True，不 cancel 掉 TaskGroup 退不出去
                renewal.cancel()
    finally:
        # 无论成败都释放：先比对 token 再删，只删自己抢到的那把锁
        try:
            await lock.release()
            print("主动释放锁成功")
        except Exception as e:
            # 租约已过期时 key 不在了，release 报错属正常兜底
            print("释放锁异常，大概率锁已经过期：", e)

if __name__ == "__main__":
    asyncio.run(main())