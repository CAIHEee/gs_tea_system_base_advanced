"""
文档加载器模块

提供多种格式文档的加载和预处理功能
支持格式：PDF, TXT, MD, DOCX, DOC, HTML
"""

import os
import sys
import json
import logging
from typing import List, Optional, Union
from pathlib import Path
from tqdm import tqdm
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    TextLoader,
    UnstructuredMarkdownLoader,
    UnstructuredPDFLoader,
    UnstructuredWordDocumentLoader,
    UnstructuredHTMLLoader
)

# 修复导入路径
_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

paths_to_add = [_src_dir, _advanced_rag_dir]
for p in paths_to_add:
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from src.config.config import FAQ_DATA_PATH, RAW_DATA_DIR
except ImportError:
    try:
        from advanced_rag.src.config.config import FAQ_DATA_PATH, RAW_DATA_DIR
    except ImportError:
        FAQ_DATA_PATH = None
        RAW_DATA_DIR = None
        logging.warning("无法导入配置，使用默认值")

logger = logging.getLogger(__name__)


class DocumentLoader:
    """文档加载器
    
    支持多种格式的文档加载
    """
    
    def __init__(self):
        """初始化文档加载器"""
        self.loaders = {
            ".pdf": UnstructuredPDFLoader,
            ".txt": TextLoader,
            ".md": UnstructuredMarkdownLoader,
            ".docx": UnstructuredWordDocumentLoader,
            ".doc": UnstructuredWordDocumentLoader,
            ".html": UnstructuredHTMLLoader,
            ".htm": UnstructuredHTMLLoader,
        }
    
    def load(self, file_path: Union[str, Path], encoding: Optional[str] = "utf-8") -> List[Document]:
        """加载单个文件
        
        Args:
            file_path: 文件路径
            encoding: 文件编码
            
        Returns:
            List[Document]: 文档列表
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        suffix = file_path.suffix.lower()
        
        if suffix not in self.loaders:
            raise ValueError(f"不支持的文件格式: {suffix}")
        
        loader_class = self.loaders[suffix]
        
        try:
            if encoding:
                loader = loader_class(str(file_path), encoding=encoding)
            else:
                loader = loader_class(str(file_path))
            
            documents = loader.load()
            
            for doc in documents:
                doc.metadata["source"] = file_path.name
            
            logger.info(f"成功加载文件: {file_path.name}, 文档数: {len(documents)}")
            return documents
            
        except Exception as e:
            logger.error(f"加载文件失败 {file_path}: {e}")
            raise
    
    def load_directory(
        self,
        directory: Union[str, Path],
        pattern: str = "**/*",
        encoding: Optional[str] = None
    ) -> List[Document]:
        """加载目录中的所有文件
        
        Args:
            directory: 目录路径
            pattern: 文件匹配模式
            encoding: 文件编码
            
        Returns:
            List[Document]: 文档列表
        """
        directory = Path(directory)
        
        if not directory.exists():
            raise FileNotFoundError(f"目录不存在: {directory}")
        
        all_documents = []
        
        files = list(directory.glob(pattern))
        files = [f for f in files if f.is_file()]
        
        for file_path in tqdm(files, desc="加载文档文件", unit="文件"):
            try:
                documents = self.load(file_path, encoding=encoding)
                all_documents.extend(documents)
            except Exception as e:
                logger.warning(f"加载文件失败 {file_path}: {e}")
                continue
        
        logger.info(f"从目录 {directory} 加载了 {len(all_documents)} 个文档")
        return all_documents
    
    def load_multiple(
        self,
        file_paths: List[Union[str, Path]],
        encoding: Optional[str] = None
    ) -> List[Document]:
        """加载多个文件
        
        Args:
            file_paths: 文件路径列表
            encoding: 文件编码
            
        Returns:
            List[Document]: 文档列表
        """
        all_documents = []
        
        for file_path in tqdm(file_paths, desc="加载文档文件", unit="文件"):
            try:
                documents = self.load(file_path, encoding=encoding)
                all_documents.extend(documents)
            except Exception as e:
                logger.warning(f"加载文件失败 {file_path}: {e}")
                continue
        
        logger.info(f"加载了 {len(all_documents)} 个文档")
        return all_documents
    
    def load_faq(self, faq_file_path: Optional[str] = None) -> List[Document]:
        """加载FAQ数据
        
        Args:
            faq_file_path: FAQ文件路径，如果为None则使用默认路径
            
        Returns:
            List[Document]: FAQ文档列表
        """
        faq_file_path = faq_file_path or FAQ_DATA_PATH
        
        if not os.path.exists(faq_file_path):
            raise FileNotFoundError(f"FAQ文件不存在: {faq_file_path}")
        
        documents = []
        
        try:
            with open(faq_file_path, 'r', encoding='utf-8') as f:
                faq_data = json.load(f)
            
            for idx, item in enumerate(tqdm(faq_data, desc="加载FAQ数据", unit="条")):
                question_data = item.get("q", "")
                answer = item.get("a", "")
                
                # 处理问题可能是字符串或列表的情况
                if isinstance(question_data, list):
                    questions = [q.strip() for q in question_data if q and isinstance(q, str)]
                elif isinstance(question_data, str):
                    questions = [question_data.strip()]
                else:
                    questions = []
                
                if not questions or not answer:
                    continue
                
                # 为每个问题创建一个文档
                for q_idx, question in enumerate(questions):
                    doc = Document(
                        page_content=question,
                        metadata={
                            "answer": answer,
                            "question": question,
                            "faq_id": idx,
                            "question_index": q_idx,
                            "source": "faq_database"
                        }
                    )
                    documents.append(doc)
            
            logger.info(f"成功加载 {len(documents)} 条FAQ数据")
            return documents
            
        except Exception as e:
            logger.error(f"加载FAQ数据失败: {e}")
            raise
    
    def get_supported_formats(self) -> List[str]:
        """获取支持的文件格式
        
        Returns:
            List[str]: 支持的文件格式列表
        """
        return list(self.loaders.keys())


class TextPreprocessor:
    """文本预处理器
    
    对文档内容进行清洗和预处理
    """
    
    def __init__(self):
        """初始化文本预处理器"""
        pass
    
    def clean_text(self, text: str) -> str:
        """清洗文本
        
        Args:
            text: 原始文本
            
        Returns:
            str: 清洗后的文本
        """
        if not text:
            return text
        
        text = text.strip()
        
        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")
        
        text = text.replace("\t", " ")
        
        import re
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r" {2,}", " ", text)
        
        return text
    
    def normalize_text(self, text: str) -> str:
        """标准化文本
        
        Args:
            text: 原始文本
            
        Returns:
            str: 标准化后的文本
        """
        if not text:
            return text
        
        text = text.strip()
        
        return text
    
    def remove_duplicates(self, documents: List[Document]) -> List[Document]:
        """去除重复文档
        
        Args:
            documents: 文档列表
            
        Returns:
            List[Document]: 去重后的文档列表
        """
        seen = set()
        unique_docs = []
        
        for doc in documents:
            content = doc.page_content.strip()
            if content not in seen:
                seen.add(content)
                unique_docs.append(doc)
        
        removed = len(documents) - len(unique_docs)
        if removed > 0:
            logger.info(f"去除了 {removed} 个重复文档")
        
        return unique_docs
    
    def preprocess(self, documents: List[Document]) -> List[Document]:
        """综合预处理
        
        Args:
            documents: 文档列表
            
        Returns:
            List[Document]: 预处理后的文档列表
        """
        processed_docs = []
        
        for doc in tqdm(documents, desc="预处理文档", unit="文档"):
            doc.page_content = self.clean_text(doc.page_content)
            doc.page_content = self.normalize_text(doc.page_content)
            
            if doc.page_content:
                processed_docs.append(doc)
        
        processed_docs = self.remove_duplicates(processed_docs)
        
        logger.info(f"预处理完成，保留 {len(processed_docs)} 个文档")
        return processed_docs


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    loader = DocumentLoader()
    preprocessor = TextPreprocessor()
    
    print("支持的文件格式:", loader.get_supported_formats())
    
    try:
        documents = loader.load_directory(RAW_DATA_DIR)
        print(f"\n加载了 {len(documents)} 个文档")
        
        processed_docs = preprocessor.preprocess(documents)
        print(f"预处理后剩余 {len(processed_docs)} 个文档")
        
        for i, doc in enumerate(processed_docs[:3], 1):
            print(f"\n文档 {i}:")
            print(f"  来源: {doc.metadata.get('source', '未知')}")
            print(f"  内容: {doc.page_content[:100]}...")
            
    except Exception as e:
        print(f"错误: {e}")
