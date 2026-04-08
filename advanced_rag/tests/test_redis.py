import redis

# 远程 Redis 配置
REDIS_HOST = "192.168.10.150"  # 你的远程服务器IP
REDIS_PORT = 6379              # Redis 默认端口
REDIS_PASSWORD = "123456"      # 你刚才设置的密码
REDIS_DB = 0

try:
    # 创建连接
    r = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        db=REDIS_DB,
        decode_responses=True,
        socket_connect_timeout=3  # 超时时间
    )

    # 测试连接
    if r.ping():
        print("✅ 远程 Redis 连接成功！")

    # 测试写入
    r.set("test_key", "hello_redis")
    print("✅ 写入成功：test_key =", r.get("test_key"))

    # 测试读取
    print("✅ 读取成功：", r.get("test_key"))

except Exception as e:
    print("❌ 连接失败，原因：", str(e))


	# 已经链接成功
	#✅ 远程 Redis 连接成功！
	#✅ 写入成功：test_key = hello_redis
	#✅ 读取成功： hello_redis