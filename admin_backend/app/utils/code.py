from enum import IntEnum


class Code(IntEnum):
    SUCCESS = 200
    CREATED = 201
    NO_CONTENT = 204
    
    BAD_REQUEST = 400
    UNAUTHORIZED = 401
    FORBIDDEN = 403
    NOT_FOUND = 404
    METHOD_NOT_ALLOWED = 405
    CONFLICT = 409
    UNPROCESSABLE_ENTITY = 422
    
    INTERNAL_ERROR = 500
    SERVICE_UNAVAILABLE = 503


class Message:
    SUCCESS = "操作成功"
    CREATED = "创建成功"
    
    BAD_REQUEST = "请求参数错误"
    UNAUTHORIZED = "未授权，请先登录"
    FORBIDDEN = "权限不足"
    NOT_FOUND = "资源不存在"
    CONFLICT = "资源冲突"
    VALIDATION_ERROR = "数据验证失败"
    
    INTERNAL_ERROR = "服务器内部错误"
    SERVICE_UNAVAILABLE = "服务暂不可用"
    
    LOGIN_SUCCESS = "登录成功"
    LOGOUT_SUCCESS = "登出成功"
    LOGIN_FAILED = "用户名或密码错误"
    PASSWORD_CHANGED = "密码修改成功"
    USER_DISABLED = "用户已被禁用"
    
    USER_CREATED = "用户创建成功"
    USER_UPDATED = "用户更新成功"
    USER_DELETED = "用户删除成功"
    USER_EXISTS = "用户名已存在"
    
    QUERY_SUCCESS = "查询成功"
