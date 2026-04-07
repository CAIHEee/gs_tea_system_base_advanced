"""
茶叶知识问答助手 - Streamlit 网页版

基于 Advanced RAG 的对话机器人
"""

import streamlit as st
import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
src_dir = project_root / "src"
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_dir))

# 检查必要的依赖
try:
    import sentence_transformers
except ImportError:
    st.error("""
    ⚠️ 缺少必要的依赖包: sentence-transformers
    
    请在当前环境中安装:
    ```bash
    pip install sentence-transformers
    ```
    
    当前 Python 路径: {}
    当前环境: {}
    """.format(sys.executable, os.environ.get('CONDA_DEFAULT_ENV', '未知')))
    st.stop()

from pipeline.dialogue_pipeline import DialoguePipeline, get_dialogue_service
from data_process.data_importer import setup_logging
import logging

# 配置日志
setup_logging()
logger = logging.getLogger(__name__)

# 页面配置
st.set_page_config(
    page_title="茶叶知识问答助手",
    page_icon="🍵",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义CSS样式
st.markdown("""
<style>
    /* 全局文字颜色 */
    .stApp {
        color: #333333 !important;
    }
    
    /* 标题样式 */
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1B5E20 !important;
        text-align: center;
        margin-bottom: 0.5rem;
        text-shadow: 1px 1px 2px rgba(0,0,0,0.1);
    }
    .sub-header {
        font-size: 1.2rem;
        color: #555555 !important;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    /* 聊天消息样式 */
    .chat-message {
        padding: 1rem;
        border-radius: 0.5rem;
        margin-bottom: 0.5rem;
        color: #333333 !important;
        font-size: 1rem;
        line-height: 1.5;
    }
    .user-message {
        background-color: #BBDEFB;
        border-left: 4px solid #1976D2;
        color: #333333 !important;
    }
    .assistant-message {
        background-color: #C8E6C9;
        border-left: 4px solid #388E3C;
        color: #333333 !important;
    }
    
    /* 策略标签样式 */
    .strategy-badge {
        display: inline-block;
        padding: 0.3rem 0.8rem;
        border-radius: 0.3rem;
        font-size: 0.85rem;
        font-weight: bold;
        margin-top: 0.5rem;
        color: #FFFFFF !important;
        text-shadow: none;
    }
    .strategy-chitchat {
        background-color: #FF9800;
    }
    .strategy-faq_exact {
        background-color: #4CAF50;
    }
    .strategy-faq_fuzzy {
        background-color: #2196F3;
    }
    .strategy-doc_retrieval {
        background-color: #9C27B0;
    }
    .strategy-none {
        background-color: #757575;
    }
    
    /* 来源信息样式 */
    .source-info {
        font-size: 0.9rem;
        color: #555555 !important;
        margin-top: 0.5rem;
        padding-top: 0.5rem;
        border-top: 1px dashed #999;
    }
    
    /* 输入框样式 */
    .stTextInput > div > div > input {
        font-size: 1.1rem;
        color: #333333 !important;
        background-color: #FFFFFF !important;
    }
    
    /* 侧边栏文字 - 改为白色 */
    .css-1d391kg, .css-163ttbj, [data-testid="stSidebar"] {
        color: #FFFFFF !important;
    }
    
    /* 侧边栏所有元素 - 改为白色 */
    [data-testid="stSidebar"] * {
        color: #FFFFFF !important;
    }
    
    /* 侧边栏标题 - 保持绿色 */
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
        color: #4CAF50 !important;
    }
    
    /* 侧边栏按钮 - 黑色文字 */
    [data-testid="stSidebar"] .stButton > button {
        color: #000000 !important;
        background-color: #F5F5F5 !important;
        border: 1px solid #DDDDDD !important;
        font-weight: bold !important;
    }
    
    /* 按钮文字 */
    .stButton > button {
        font-weight: bold;
        color: #FFFFFF !important;
        background-color: #1976D2 !important;
        border: none !important;
    }
    
    /* 快捷问题按钮 */
    .stButton > button[kind="secondary"] {
        color: #333333 !important;
        background-color: #F5F5F5 !important;
        border: 1px solid #DDDDDD !important;
    }
    
    /* 所有文字颜色 */
    p, span, label, div {
        color: #333333 !important;
    }
    
    /* 输入框占位符 */
    ::placeholder {
        color: #888888 !important;
    }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """初始化会话状态"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    
    if "conversation_id" not in st.session_state:
        import uuid
        st.session_state.conversation_id = str(uuid.uuid4())
    
    if "pipeline" not in st.session_state:
        st.session_state.pipeline = None
    
    if "show_sources" not in st.session_state:
        st.session_state.show_sources = True


def get_pipeline():
    """获取或初始化 Pipeline"""
    if st.session_state.pipeline is None:
        with st.spinner("正在初始化系统..."):
            st.session_state.pipeline = DialoguePipeline()
    return st.session_state.pipeline


def display_message(role: str, content: str, strategy: str = None, sources: list = None):
    """显示消息
    
    Args:
        role: 角色 (user/assistant)
        content: 消息内容
        strategy: 处理策略
        sources: 来源列表
    """
    if role == "user":
        st.markdown(f"""
        <div class="chat-message user-message">
            <strong>👤 用户</strong><br>
            {content}
        </div>
        """, unsafe_allow_html=True)
    else:
        strategy_class = f"strategy-{strategy}" if strategy else "strategy-none"
        strategy_text = {
            "chitchat": "🗣️ 闲聊",
            "faq_exact": "📚 FAQ精确匹配",
            "faq_fuzzy": "🔍 FAQ模糊匹配",
            "doc_retrieval": "📄 文档检索",
            "none": "❓ 无匹配"
        }.get(strategy, strategy)
        
        sources_html = ""
        if sources and st.session_state.show_sources:
            sources_str = ", ".join(sources)
            sources_html = f'<div class="source-info">📎 来源: {sources_str}</div>'
        
        st.markdown(f"""
        <div class="chat-message assistant-message">
            <strong>🤖 助手</strong><br>
            {content}
            <div class="strategy-badge {strategy_class}">{strategy_text}</div>
            {sources_html}
        </div>
        """, unsafe_allow_html=True)


def main():
    """主函数"""
    init_session_state()
    
    # 侧边栏
    with st.sidebar:
        st.markdown("## 🍵 系统设置")
        
        # 显示系统状态
        st.markdown("### 📊 系统状态")
        try:
            pipeline = get_pipeline()
            stats = pipeline.get_stats()
            
            col1, col2 = st.columns(2)
            with col1:
                st.metric("FAQ数量", stats['faq_count'])
            with col2:
                st.metric("文档数量", stats['doc_count'])
            
            st.metric("活跃对话", stats['active_conversations'])
        except Exception as e:
            st.error(f"获取状态失败: {e}")
        
        st.markdown("---")
        
        # 设置选项
        st.markdown("### ⚙️ 设置")
        st.session_state.show_sources = st.checkbox(
            "显示来源信息",
            value=st.session_state.show_sources
        )
        
        st.markdown("---")
        
        # 操作按钮
        st.markdown("### 🛠️ 操作")
        
        if st.button("🗑️ 清空对话", use_container_width=True):
            st.session_state.messages = []
            st.session_state.conversation_id = str(__import__('uuid').uuid4())
            st.rerun()
        
        if st.button("🔄 重置系统", use_container_width=True):
            st.session_state.pipeline = None
            st.session_state.messages = []
            st.session_state.conversation_id = str(__import__('uuid').uuid4())
            st.rerun()
        
        st.markdown("---")
        
        # 关于
        st.markdown("### ℹ️ 关于")
        st.markdown("""
        **茶叶知识问答助手**
        
        基于 Advanced RAG 技术构建：
        - 🎯 意图识别
        - 💬 闲聊检测
        - 🔍 FAQ检索
        - 📚 文档检索
        - 🧠 LLM生成
        
        使用通义千问 API
        """)
    
    # 主界面
    st.markdown('<div class="main-header">🍵 茶叶知识问答助手</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">基于 Advanced RAG 的智能问答系统</div>', unsafe_allow_html=True)
    
    # 显示对话历史
    for msg in st.session_state.messages:
        display_message(
            msg["role"],
            msg["content"],
            msg.get("strategy"),
            msg.get("sources")
        )
    
    # 输入框
    st.markdown("---")
    
    col1, col2 = st.columns([6, 1])
    
    with col1:
        user_input = st.text_input(
            "输入您的问题",
            placeholder="例如：什么是绿茶？它有什么功效？",
            key="user_input",
            label_visibility="collapsed"
        )
    
    with col2:
        send_button = st.button("发送", use_container_width=True, type="primary")
    
    # 处理用户输入
    if send_button and user_input.strip():
        # 添加用户消息
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })
        
        # 显示用户消息
        display_message("user", user_input)
        
        # 获取回答
        with st.spinner("正在思考..."):
            try:
                pipeline = get_pipeline()
                result = pipeline.process(
                    user_input,
                    st.session_state.conversation_id
                )
                
                if result.get("success"):
                    answer = result.get("answer", "")
                    strategy = result.get("strategy", "none")
                    sources = result.get("sources", [])
                    
                    # 添加助手消息
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "strategy": strategy,
                        "sources": sources
                    })
                    
                    # 显示助手消息
                    display_message("assistant", answer, strategy, sources)
                else:
                    error_msg = result.get("error", "处理失败")
                    st.error(f"错误: {error_msg}")
                    
            except Exception as e:
                st.error(f"发生异常: {str(e)}")
                logger.exception("处理用户输入时发生异常")
        
        # 清空输入框
        st.rerun()
    
    # 快捷问题
    st.markdown("---")
    st.markdown("**💡 快捷问题:**")
    
    quick_questions = [
        "你好",
        "什么是绿茶？",
        "红茶和绿茶有什么区别？",
        "茶叶怎么保存？",
        "谢谢"
    ]
    
    cols = st.columns(len(quick_questions))
    for i, question in enumerate(quick_questions):
        with cols[i]:
            if st.button(question, key=f"quick_{i}", use_container_width=True):
                st.session_state.user_input = question
                st.rerun()


if __name__ == "__main__":
    main()
