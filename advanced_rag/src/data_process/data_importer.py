"""
数据导入器模块

用于运行时动态导入数据到向量数据库
主要场景：
1. API 接口调用（如从管理后台导入）
2. 单文档/文本快速导入
3. FAQ 条目增量添加


"""

import os
import logging
import sys
from typing import Optional, List, Dict, Any
from datetime import datetime
from langchain_core.documents import Document

_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

paths_to_add = [_src_dir, _advanced_rag_dir]
for p in paths_to_add:
    if p not in sys.path:
        sys.path.insert(0, p)

from src.storage.vector_db_impl import VectorDatabaseManager
from src.data_process.loader_impl import DocumentLoader, TextPreprocessor
from src.data_process.splitter_impl import TextSplitter
from src.config.config import (
    FAQ_DATA_PATH,
    RAW_DATA_DIR,
    LOG_LEVEL,
    LOG_FORMAT
)

logger = logging.getLogger(__name__)


class DataImporter:
    """数据导入器
    
    将FAQ和文档数据导入到向量数据库
    """
    
    def __init__(self):
        """初始化数据导入器"""
        self.faq_db = VectorDatabaseManager.get_faq_db()
        self.doc_db = VectorDatabaseManager.get_doc_db()
        
        logger.info("初始化数据导入器")
    
    def import_faq(
        self,
        faq_file_path: Optional[str] = None,
        force_rebuild: bool = False
    ) -> bool:
        """导入FAQ数据
        
        Args:
            faq_file_path: FAQ文件路径
            force_rebuild: 是否强制重建
            
        Returns:
            bool: 是否成功
        """
        faq_file_path = faq_file_path or FAQ_DATA_PATH
        
        if not os.path.exists(faq_file_path):
            logger.error(f"FAQ文件不存在: {faq_file_path}")
            return False
        
        if not force_rebuild and not self.faq_db.is_empty():
            logger.info(f"FAQ数据库已存在，跳过导入（使用force_rebuild=True强制重建）")
            return True
        
        try:
            logger.info("=" * 50)
            logger.info("开始导入FAQ数据")
            logger.info("=" * 50)
            
            if force_rebuild:
                logger.info("清空现有FAQ数据库...")
                self.faq_db.clear()
            
            loader = DocumentLoader()
            documents = loader.load_faq(faq_file_path)
            
            if not documents:
                logger.warning("未加载到FAQ文档")
                return False
            
            logger.info(f"加载了 {len(documents)} 条FAQ")
            
            success = self.faq_db.add_documents(documents)
            
            if success:
                logger.info(f"FAQ导入成功，总数: {self.faq_db.get_count()}")
                logger.info("=" * 50)
                return True
            else:
                logger.error("FAQ导入失败")
                return False
                
        except Exception as e:
            logger.error(f"导入FAQ数据失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def import_documents(
        self,
        directory: Optional[str] = None,
        force_rebuild: bool = False
    ) -> bool:
        """导入文档数据
        
        Args:
            directory: 文档目录路径
            force_rebuild: 是否强制重建
            
        Returns:
            bool: 是否成功
        """
        directory = directory or RAW_DATA_DIR
        
        if not os.path.exists(directory):
            logger.error(f"文档目录不存在: {directory}")
            return False
        
        if not force_rebuild and not self.doc_db.is_empty():
            logger.info(f"文档数据库已存在，跳过导入（使用force_rebuild=True强制重建）")
            return True
        
        try:
            logger.info("=" * 50)
            logger.info("开始导入文档数据")
            logger.info("=" * 50)
            
            if force_rebuild:
                logger.info("清空现有文档数据库...")
                self.doc_db.clear()
            
            processor = DocumentProcessor()
            documents = processor.process_directory(directory)
            
            if not documents:
                logger.warning("未加载到文档")
                return False
            
            logger.info(f"处理了 {len(documents)} 个文档块")
            
            success = self.doc_db.add_documents(documents)
            
            if success:
                logger.info(f"文档导入成功，总数: {self.doc_db.get_count()}")
                logger.info("=" * 50)
                return True
            else:
                logger.error("文档导入失败")
                return False
                
        except Exception as e:
            logger.error(f"导入文档数据失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def import_all(
        self,
        force_rebuild: bool = False
    ) -> bool:
        """导入所有数据
        
        Args:
            force_rebuild: 是否强制重建
            
        Returns:
            bool: 是否全部成功
        """
        logger.info("=" * 50)
        logger.info("开始导入所有数据")
        logger.info("=" * 50)
        
        faq_success = self.import_faq(force_rebuild=force_rebuild)
        doc_success = self.import_documents(force_rebuild=force_rebuild)
        
        all_success = faq_success and doc_success
        
        logger.info("=" * 50)
        if all_success:
            logger.info("所有数据导入成功！")
        else:
            logger.warning("部分数据导入失败")
        logger.info("=" * 50)
        
        return all_success
    
    def get_import_status(self) -> dict:
        """获取导入状态
        
        Returns:
            dict: 导入状态信息
        """
        faq_count = self.faq_db.get_count()
        doc_count = self.doc_db.get_count()
        
        return {
            "faq_imported": faq_count > 0,
            "faq_count": faq_count,
            "doc_imported": doc_count > 0,
            "doc_count": doc_count,
            "ready": faq_count > 0 or doc_count > 0
        }
    
    def import_single_document(
        self,
        file_path: str,
        source_name: Optional[str] = None,
        force_rebuild: bool = False
    ) -> bool:
        """导入单个文档文件
        
        Args:
            file_path: 文档文件路径
            force_rebuild: 是否强制重建（清空后导入）
            
        Returns:
            bool: 是否成功
        """
        if not os.path.exists(file_path):
            logger.error(f"文档文件不存在: {file_path}")
            return False
        
        try:
            logger.info("=" * 50)
            logger.info(f"开始导入单个文档: {file_path}")
            logger.info("=" * 50)
            
            if force_rebuild:
                logger.info("清空现有文档数据库...")
                self.doc_db.clear()
            
            loader = DocumentLoader()
            preprocessor = TextPreprocessor()
            splitter = TextSplitter()
            
            documents = loader.load(file_path)
            if not documents:
                logger.warning("未加载到文档内容")
                return False
            
            logger.info(f"加载了 {len(documents)} 个文档")
            
            processed_docs = preprocessor.preprocess(documents)
            split_docs = splitter.split_documents(processed_docs)
            
            logger.info(f"分割后共 {len(split_docs)} 个文本块")
            
            success = self.doc_db.add_documents(split_docs)
            
            if success:
                logger.info(f"文档导入成功，总数: {self.doc_db.get_count()}")
                return True
            else:
                logger.error("文档导入失败")
                return False
                
        except Exception as e:
            logger.error(f"导入单个文档失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def import_multiple_documents(
        self,
        file_paths: List[str],
        source_names: Optional[List[str]] = None,
        force_rebuild: bool = False
    ) -> Dict[str, Any]:
        """批量导入多个文档文件
        
        Args:
            file_paths: 文档文件路径列表
            force_rebuild: 是否强制重建
            
        Returns:
            Dict: 导入结果统计
        """
        if not file_paths:
            logger.error("文件路径列表为空")
            return {"success": 0, "failed": 0, "total": 0}
        
        try:
            logger.info("=" * 50)
            logger.info(f"开始批量导入 {len(file_paths)} 个文档")
            logger.info("=" * 50)
            
            if force_rebuild:
                logger.info("清空现有文档数据库...")
                self.doc_db.clear()
            
            loader = DocumentLoader()
            preprocessor = TextPreprocessor()
            splitter = TextSplitter()
            
            all_documents = []
            success_count = 0
            failed_count = 0
            
            for index, file_path in enumerate(file_paths):
                if not os.path.exists(file_path):
                    logger.warning(f"文件不存在，跳过: {file_path}")
                    failed_count += 1
                    continue
                
                try:
                    docs = loader.load(file_path)
                    if docs:
                        all_documents.extend(docs)
                        success_count += 1
                        logger.info(f"加载成功: {os.path.basename(file_path)} ({len(docs)} 个文档)")
                    else:
                        failed_count += 1
                        logger.warning(f"文件内容为空: {file_path}")
                except Exception as e:
                    failed_count += 1
                    logger.error(f"加载文件失败 {file_path}: {e}")
            
            if not all_documents:
                logger.warning("未加载到任何文档内容")
                return {"success": success_count, "failed": failed_count, "total": len(file_paths)}
            
            processed_docs = preprocessor.preprocess(all_documents)
            split_docs = splitter.split_documents(processed_docs)
            
            logger.info(f"分割后共 {len(split_docs)} 个文本块")
            
            success = self.doc_db.add_documents(split_docs)
            
            if success:
                logger.info(f"批量导入成功，总数: {self.doc_db.get_count()}")
            
            return {
                "success": success_count,
                "failed": failed_count,
                "total": len(file_paths),
                "chunks": len(split_docs),
                "db_total": self.doc_db.get_count()
            }
                
        except Exception as e:
            logger.error(f"批量导入文档失败: {e}")
            import traceback
            traceback.print_exc()
            return {"success": 0, "failed": len(file_paths), "total": len(file_paths)}
    
    def import_text(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """直接导入文本到文档向量库
        
        Args:
            text: 文本内容
            metadata: 元数据（如来源、标题等）
            
        Returns:
            bool: 是否成功
        """
        if not text or not text.strip():
            logger.error("文本内容为空")
            return False
        
        try:
            logger.info("=" * 50)
            logger.info("开始导入文本到文档向量库")
            logger.info("=" * 50)
            
            default_metadata = {
                "source": "text_input",
                "title": metadata.get("title", "手动输入文本") if metadata else "手动输入文本",
                "created_at": datetime.now().isoformat()
            }
            
            if metadata:
                default_metadata.update(metadata)
            
            splitter = TextSplitter()
            chunks = splitter.split_text(text)
            
            documents = []
            for i, chunk in enumerate(chunks):
                doc = Document(
                    page_content=chunk,
                    metadata={
                        **default_metadata,
                        "chunk_id": f"text_{datetime.now().strftime('%Y%m%d%H%M%S')}_{i}",
                        "chunk_index": i,
                        "total_chunks": len(chunks)
                    }
                )
                documents.append(doc)
            
            logger.info(f"文本分割为 {len(documents)} 个文本块")
            
            success = self.doc_db.add_documents(documents)
            
            if success:
                logger.info(f"文本导入成功，文档总数: {self.doc_db.get_count()}")
                return True
            else:
                logger.error("文本导入失败")
                return False
                
        except Exception as e:
            logger.error(f"导入文本失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def add_faq_items(
        self,
        faq_items: List[Dict[str, str]],
        source: str = "manual_input"
    ) -> Dict[str, Any]:
        """增量添加FAQ条目
        
        Args:
            faq_items: FAQ条目列表，每项包含question和answer
            source: 来源标识
            
        Returns:
            Dict: 添加结果
        """
        if not faq_items:
            logger.error("FAQ条目列表为空")
            return {"success": False, "added": 0}
        
        try:
            logger.info("=" * 50)
            logger.info(f"开始添加 {len(faq_items)} 条FAQ")
            logger.info("=" * 50)
            
            documents = []
            for i, item in enumerate(faq_items):
                question = item.get("question", "").strip()
                answer = item.get("answer", "").strip()
                
                if not question or not answer:
                    logger.warning(f"跳过无效条目 {i+1}: 问题或答案为空")
                    continue
                
                doc = Document(
                    page_content=question,
                    metadata={
                        "question": question,
                        "answer": answer,
                        "source": source,
                        "faq_id": f"faq_{datetime.now().strftime('%Y%m%d%H%M%S')}_{i}",
                        "created_at": datetime.now().isoformat()
                    }
                )
                documents.append(doc)
            
            if not documents:
                logger.warning("没有有效的FAQ条目")
                return {"success": False, "added": 0}
            
            success = self.faq_db.add_documents(documents)
            
            if success:
                logger.info(f"FAQ添加成功，总数: {self.faq_db.get_count()}")
                return {
                    "success": True,
                    "added": len(documents),
                    "total": self.faq_db.get_count()
                }
            else:
                logger.error("FAQ添加失败")
                return {"success": False, "added": 0}
                
        except Exception as e:
            logger.error(f"添加FAQ失败: {e}")
            import traceback
            traceback.print_exc()
            return {"success": False, "added": 0}


def setup_logging(level: str = LOG_LEVEL, format_str: str = LOG_FORMAT):
    """配置日志
    
    Args:
        level: 日志级别
        format_str: 日志格式
    """
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=format_str
    )


if __name__ == "__main__":
    setup_logging()
    
    importer = DataImporter()
    
    print("=" * 50)
    print("茶叶知识问答助手 - 数据导入工具")
    print("=" * 50)
    
    status = importer.get_import_status()
    print(f"\n当前导入状态:")
    print(f"  FAQ已导入: {status['faq_imported']} (数量: {status['faq_count']})")
    print(f"  文档已导入: {status['doc_imported']} (数量: {status['doc_count']})")
    print(f"  系统就绪: {status['ready']}")
    
    print("\n" + "=" * 50)
    print("开始导入数据")
    print("=" * 50)
    
    success = importer.import_all(force_rebuild=True)
    
    if success:
        print("\n✓ 数据导入成功！")
    else:
        print("\n✗ 数据导入失败，请检查日志")
    
    final_status = importer.get_import_status()
    print(f"\n最终状态:")
    print(f"  FAQ数量: {final_status['faq_count']}")
    print(f"  文档数量: {final_status['doc_count']}")
