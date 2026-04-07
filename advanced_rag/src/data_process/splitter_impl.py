"""
文本分割器模块

将长文档分割成适合检索的文本块
"""

import logging
import os
import sys
from typing import List, Optional
from tqdm import tqdm
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 修复导入路径
_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

paths_to_add = [_src_dir, _advanced_rag_dir]
for p in paths_to_add:
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from src.config.config import CHUNK_SIZE, CHUNK_OVERLAP
except ImportError:
    try:
        from advanced_rag.src.config.config import CHUNK_SIZE, CHUNK_OVERLAP
    except ImportError:
        CHUNK_SIZE = 450
        CHUNK_OVERLAP = 50
        logging.warning("无法导入配置，使用默认值")

logger = logging.getLogger(__name__)


class TextSplitter:
    """文本分割器
    
    将长文档分割成适合检索的文本块
    """
    
    def __init__(
        self,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
        separators: Optional[List[str]] = None,
        length_function: Optional[callable] = None
    ):
        """初始化文本分割器
        
        Args:
            chunk_size: 块大小
            chunk_overlap: 块重叠
            separators: 分隔符列表
            length_function: 长度计算函数
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        if separators is None:
            separators = ["\n\n", "\n", "。", "！", "？", "；", " ", ""]
        
        if length_function is None:
            length_function = len
        
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators,
            length_function=length_function,
        )
        
        logger.info(f"初始化文本分割器: chunk_size={chunk_size}, chunk_overlap={chunk_overlap}")
    
    def split_documents(self, documents: List[Document]) -> List[Document]:
        """分割文档列表
        
        Args:
            documents: 文档列表
            
        Returns:
            List[Document]: 分割后的文档列表
        """
        try:
            split_docs = self.splitter.split_documents(documents)
            
            for i, doc in enumerate(split_docs):
                doc.metadata["chunk_id"] = i
                if "chunk_index" not in doc.metadata:
                    doc.metadata["chunk_index"] = 0
            
            logger.info(f"将 {len(documents)} 个文档分割为 {len(split_docs)} 个文本块")
            return split_docs
            
        except Exception as e:
            logger.error(f"分割文档失败: {e}")
            raise
    
    def split_text(self, text: str) -> List[str]:
        """分割文本
        
        Args:
            text: 文本内容
            
        Returns:
            List[str]: 分割后的文本列表
        """
        return self.splitter.split_text(text)
    
    def split_documents_with_metadata(
        self,
        documents: List[Document]
    ) -> List[Document]:
        """分割文档并保留元数据
        
        Args:
            documents: 文档列表
            
        Returns:
            List[Document]: 分割后的文档列表
        """
        split_docs = []
        
        for doc_idx, doc in enumerate(tqdm(documents, desc="分割文档", unit="文档")):
            chunks = self.split_text(doc.page_content)
            
            for chunk_idx, chunk in enumerate(chunks):
                new_doc = Document(
                    page_content=chunk,
                    metadata={
                        **doc.metadata,
                        "chunk_id": f"{doc_idx}_{chunk_idx}",
                        "chunk_index": chunk_idx,
                        "total_chunks": len(chunks),
                        "original_doc_id": doc_idx
                    }
                )
                split_docs.append(new_doc)
        
        logger.info(f"将 {len(documents)} 个文档分割为 {len(split_docs)} 个文本块")
        return split_docs


class DocumentProcessor:
    """文档处理器
    
    整合文档加载、预处理和分割功能
    """
    
    def __init__(
        self,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP
    ):
        """初始化文档处理器
        
        Args:
            chunk_size: 块大小
            chunk_overlap: 块重叠
        """
        from .loader_impl import DocumentLoader, TextPreprocessor
        
        self.loader = DocumentLoader()
        self.preprocessor = TextPreprocessor()
        self.splitter = TextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
    
    def process_documents(
        self,
        documents: List[Document],
        preprocess: bool = True,
        split: bool = True
    ) -> List[Document]:
        """处理文档
        
        Args:
            documents: 文档列表
            preprocess: 是否预处理
            split: 是否分割
            
        Returns:
            List[Document]: 处理后的文档列表
        """
        if preprocess:
            documents = self.preprocessor.preprocess(documents)
        
        if split:
            documents = self.splitter.split_documents_with_metadata(documents)
        
        return documents
    
    def process_directory(
        self,
        directory: str,
        preprocess: bool = True,
        split: bool = True
    ) -> List[Document]:
        """处理目录中的所有文档
        
        Args:
            directory: 目录路径
            preprocess: 是否预处理
            split: 是否分割
            
        Returns:
            List[Document]: 处理后的文档列表
        """
        documents = self.loader.load_directory(directory)
        return self.process_documents(documents, preprocess, split)
    
    def process_faq(
        self,
        faq_file_path: Optional[str] = None,
        split: bool = False
    ) -> List[Document]:
        """处理FAQ数据
        
        Args:
            faq_file_path: FAQ文件路径
            split: 是否分割（FAQ通常不需要分割）
            
        Returns:
            List[Document]: 处理后的文档列表
        """
        documents = self.loader.load_faq(faq_file_path)
        
        if split:
            documents = self.splitter.split_documents_with_metadata(documents)
        
        return documents


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    from src.config.config import RAW_DATA_DIR
    
    processor = DocumentProcessor()
    
    try:
        documents = processor.process_directory(RAW_DATA_DIR)
        print(f"\n处理了 {len(documents)} 个文档块")
        
        for i, doc in enumerate(documents[:3], 1):
            print(f"\n文档块 {i}:")
            print(f"  来源: {doc.metadata.get('source', '未知')}")
            print(f"  块ID: {doc.metadata.get('chunk_id', '未知')}")
            print(f"  内容: {doc.page_content[:100]}...")
            
    except Exception as e:
        print(f"错误: {e}")
