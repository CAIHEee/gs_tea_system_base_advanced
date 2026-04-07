import logging
from typing import List, Optional

logger = logging.getLogger(__name__)


class IntentRecognizer:
    """意图识别器
    
    识别用户查询的意图，包括闲聊检测
    """
    
    CHITCHAT_PATTERNS = [
        "你好", "您好", "嗨", "hello", "hi", "hey",
        "早上好", "下午好", "晚上好", "早安", "晚安",
        "谢谢", "感谢", "多谢", "谢了", "谢谢啦",
        "再见", "拜拜", "bye", "goodbye", "下次见", "回头见",
        "你是谁", "你叫什么", "你能做什么", "你是干什么的", "你是干嘛的",
        "在吗", "在不在", "有人吗", "哈喽", "在么",
    ]
    
    TEA_KEYWORDS = [
        "茶叶", "茶", "绿茶", "红茶", "乌龙茶", "白茶", "黄茶", "黑茶",
        "普洱", "龙井", "碧螺春", "铁观音", "大红袍",
        "泡茶", "冲泡", "茶具", "茶壶", "茶杯",
        "茶道", "茶艺", "茶文化", "茶历史",
        "茶多酚", "咖啡碱", "茶氨酸", "茶毫",
        "春茶", "夏茶", "秋茶", "明前茶", "雨前茶",
        "高山茶", "茶园", "茶树", "茶芽", "茶叶",
        "鉴别", "挑选", "保存", "储存", "功效", "作用",
        "分类", "种类", "品种", "产地", "产区"
    ]
    
    def __init__(self):
        """初始化意图识别器"""
        pass
    
    def is_chitchat(self, query: str) -> bool:
        """检测是否为闲聊/问候
        
        Args:
            query: 用户查询
            
        Returns:
            bool: 是否为闲聊
        """
        query_lower = query.lower().strip()
        
        for pattern in self.CHITCHAT_PATTERNS:
            if pattern in query_lower:
                return True
        
        return False
    
    def generate_chitchat_response(self, query: str) -> str:
        """生成闲聊回复
        
        Args:
            query: 用户查询
            
        Returns:
            str: 闲聊回复
        """
        query_lower = query.lower().strip()
        
        if any(word in query_lower for word in ["你好", "您好", "嗨", "hello", "hi"]):
            return """你好呀！我是茶叶知识问答助手，很高兴为你服务！
            
我可以帮你：
- 查询茶叶种类、特点、鉴别方法
- 了解泡茶技巧、茶具选择
- 解答茶叶保存、功效等问题
- 提供茶叶历史、文化等知识

有什么关于茶叶的问题想问吗？"""
        
        if any(word in query_lower for word in ["谢谢", "感谢", "多谢"]):
            return "不客气！很高兴能帮到你～如果还有其他关于茶叶的问题，随时来找我哦！"
        
        if any(word in query_lower for word in ["再见", "拜拜", "bye"]):
            return "再见！有问题随时来找我，我会一直在这里为你提供茶叶知识帮助～"
        
        if any(word in query_lower for word in ["你是谁", "你叫什么", "你能做什么"]):
            return """我是茶叶知识问答助手！

我的能力：
- 茶叶知识查询：六大茶类、鉴别方法、泡茶技巧
- 茶叶文化介绍：历史渊源、文化内涵、茶道艺术
- 实用信息提供：保存方法、功效作用、选购建议
- 专业问题解答：冲泡参数、茶具选择、品质评判

有什么关于茶叶的问题可以帮你的吗？"""
        
        if any(word in query_lower for word in ["在吗", "在不在", "有人吗"]):
            return "在的！我是茶叶知识问答助手，有什么关于茶叶的问题想问吗？"
        
        return "你好呀！我是茶叶知识问答助手，有什么关于茶叶的问题想问吗？"
    
    def classify_intent(self, query: str) -> str:
        """
        对用户查询进行意图分类
        
        Args:
            query: 用户查询
            
        Returns:
            str: 意图类别
                - "chitchat" - 闲聊
                - "tea" - 茶叶相关
                - "general" - 通用查询
        """
        query_lower = query.lower().strip()
        
        if self.is_chitchat(query):
            return "chitchat"
        
        for keyword in self.TEA_KEYWORDS:
            if keyword in query_lower:
                return "tea"
        
        return "general"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    recognizer = IntentRecognizer()
    
    test_queries = [
        "你好",
        "什么是绿茶？",
        "谢谢",
        "今天天气怎么样？",
        "再见",
        "如何鉴别茶叶？"
    ]
    
    for query in test_queries:
        intent = recognizer.classify_intent(query)
        print(f"\n查询: {query}")
        print(f"意图: {intent}")
        
        if intent == "chitchat":
            response = recognizer.generate_chitchat_response(query)
            print(f"回复: {response[:100]}...")
