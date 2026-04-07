"""
知识库更新器 - 支持两种更新策略

1. Chunk 级增量更新：细粒度更新，只处理变更的文本块
2. 文档级覆盖更新：文档级全量更新，替换整个文档
"""

import os
import json
import hashlib
from typing import List, Dict, Set, Tuple, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
from tqdm import tqdm
from langchain_core.documents import Document
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

import sys
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from src.config.config import DOC_VECTORSTORE_PATH, LOCAL_EMBEDDING_MODEL_PATH as EMBEDDING_MODEL_PATH, DEVICE
from src.data_process.loader_impl import DocumentLoader, TextPreprocessor
from src.data_process.splitter_impl import TextSplitter


class UpdateStrategy(Enum):
    """更新策略枚举"""
    CHUNK_UPDATE = "chunk"           # Chunk 级增量更新
    DOCUMENT_OVERWRITE = "overwrite" # 文档级覆盖更新


@dataclass
class ChunkInfo:
    """文本块信息"""
    chunk_id: str           # 唯一标识
    doc_source: str         # 所属文档源
    content_hash: str       # 内容哈希
    content: str            # 内容
    metadata: dict          # 元数据
    created_at: str         # 创建时间
    updated_at: str         # 更新时间
    version: int = 1        # 版本号


@dataclass
class DocumentInfo:
    """文档信息"""
    source: str             # 文档源
    file_hash: str          # 文件哈希
    file_size: int          # 文件大小
    modified_time: float    # 修改时间
    chunk_count: int        # 文本块数量
    chunk_ids: List[str]    # 文本块 ID 列表
    created_at: str         # 创建时间
    updated_at: str         # 更新时间
    version: int = 1        # 版本号


class UpdateManager:
    """更新管理器 - 管理文档和 Chunk 的元数据"""
    
    def __init__(self, metadata_path: str = None):
        """初始化更新管理器
        
        Args:
            metadata_path: 元数据存储路径
        """
        if metadata_path is None:
            metadata_path = os.path.join(DOC_VECTORSTORE_PATH, "update_metadata.json")
        
        self.metadata_path = metadata_path
        self.documents: Dict[str, DocumentInfo] = {}
        self.chunks: Dict[str, ChunkInfo] = {}
        self._load_metadata()
    
    def _load_metadata(self):
        """加载元数据"""
        if os.path.exists(self.metadata_path):
            try:
                with open(self.metadata_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                    for source, doc_dict in data.get('documents', {}).items():
                        self.documents[source] = DocumentInfo(**doc_dict)
                    
                    for chunk_id, chunk_dict in data.get('chunks', {}).items():
                        self.chunks[chunk_id] = ChunkInfo(**chunk_dict)
                        
                print(f"已加载元数据：{len(self.documents)} 个文档，{len(self.chunks)} 个文本块")
            except Exception as e:
                print(f"加载元数据失败：{e}")
                self.documents = {}
                self.chunks = {}
    
    def _save_metadata(self):
        """保存元数据"""
        try:
            os.makedirs(os.path.dirname(self.metadata_path), exist_ok=True)
            
            data = {
                'documents': {
                    source: asdict(doc_info) 
                    for source, doc_info in self.documents.items()
                },
                'chunks': {
                    chunk_id: asdict(chunk_info)
                    for chunk_id, chunk_info in self.chunks.items()
                },
                'last_updated': datetime.now().isoformat()
            }
            
            with open(self.metadata_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            print(f"保存元数据失败：{e}")
    
    def compute_file_hash(self, file_path: str) -> str:
        """计算文件哈希"""
        hasher = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    
    def compute_content_hash(self, content: str) -> str:
        """计算内容哈希"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def get_document_info(self, source: str) -> Optional[DocumentInfo]:
        """获取文档信息"""
        return self.documents.get(source)
    
    def get_chunk_info(self, chunk_id: str) -> Optional[ChunkInfo]:
        """获取 Chunk 信息"""
        return self.chunks.get(chunk_id)
    
    def get_document_chunks(self, source: str) -> List[ChunkInfo]:
        """获取文档的所有 Chunk 信息"""
        doc_info = self.documents.get(source)
        if not doc_info:
            return []
        return [
            self.chunks.get(chunk_id) 
            for chunk_id in doc_info.chunk_ids 
            if chunk_id in self.chunks
        ]
    
    def is_document_modified(self, file_path: str) -> bool:
        """检查文档是否已修改"""
        source = os.path.basename(file_path)
        doc_info = self.documents.get(source)
        
        if not doc_info:
            return True
        
        current_hash = self.compute_file_hash(file_path)
        if current_hash != doc_info.file_hash:
            return True
        
        current_mtime = os.path.getmtime(file_path)
        if current_mtime != doc_info.modified_time:
            return True
        
        return False
    
    def update_document_info(self, source: str, file_path: str, chunk_ids: List[str]):
        """更新文档信息"""
        current_time = datetime.now().isoformat()
        file_hash = self.compute_file_hash(file_path)
        file_size = os.path.getsize(file_path)
        modified_time = os.path.getmtime(file_path)
        
        if source in self.documents:
            old_info = self.documents[source]
            self.documents[source] = DocumentInfo(
                source=source,
                file_hash=file_hash,
                file_size=file_size,
                modified_time=modified_time,
                chunk_count=len(chunk_ids),
                chunk_ids=chunk_ids,
                created_at=old_info.created_at,
                updated_at=current_time,
                version=old_info.version + 1
            )
        else:
            self.documents[source] = DocumentInfo(
                source=source,
                file_hash=file_hash,
                file_size=file_size,
                modified_time=modified_time,
                chunk_count=len(chunk_ids),
                chunk_ids=chunk_ids,
                created_at=current_time,
                updated_at=current_time,
                version=1
            )
        
        self._save_metadata()
    
    def update_chunk_info(self, chunk_id: str, doc_source: str, content: str, metadata: dict):
        """更新 Chunk 信息"""
        current_time = datetime.now().isoformat()
        content_hash = self.compute_content_hash(content)
        
        if chunk_id in self.chunks:
            old_info = self.chunks[chunk_id]
            self.chunks[chunk_id] = ChunkInfo(
                chunk_id=chunk_id,
                doc_source=doc_source,
                content_hash=content_hash,
                content=content,
                metadata=metadata,
                created_at=old_info.created_at,
                updated_at=current_time,
                version=old_info.version + 1
            )
        else:
            self.chunks[chunk_id] = ChunkInfo(
                chunk_id=chunk_id,
                doc_source=doc_source,
                content_hash=content_hash,
                content=content,
                metadata=metadata,
                created_at=current_time,
                updated_at=current_time,
                version=1
            )
    
    def remove_document(self, source: str) -> List[str]:
        """移除文档及其所有 Chunk"""
        doc_info = self.documents.pop(source, None)
        removed_chunk_ids = []
        
        if doc_info:
            for chunk_id in doc_info.chunk_ids:
                if chunk_id in self.chunks:
                    del self.chunks[chunk_id]
                    removed_chunk_ids.append(chunk_id)
        
        self._save_metadata()
        return removed_chunk_ids
    
    def remove_chunks(self, chunk_ids: List[str]):
        """移除指定 Chunk"""
        for chunk_id in chunk_ids:
            self.chunks.pop(chunk_id, None)
        
        for source, doc_info in self.documents.items():
            doc_info.chunk_ids = [
                cid for cid in doc_info.chunk_ids 
                if cid not in chunk_ids
            ]
            doc_info.chunk_count = len(doc_info.chunk_ids)
        
        self._save_metadata()


class KnowledgeBaseUpdater:
    """知识库更新器 - 支持增量更新"""
    
    def __init__(
        self, 
        vectorstore_path: str = DOC_VECTORSTORE_PATH,
        strategy: UpdateStrategy = UpdateStrategy.CHUNK_UPDATE
    ):
        """初始化知识库更新器
        
        Args:
            vectorstore_path: 向量存储路径
            strategy: 更新策略
        """
        self.vectorstore_path = vectorstore_path
        self.strategy = strategy
        
        self.update_manager = UpdateManager(
            metadata_path=os.path.join(vectorstore_path, "update_metadata.json")
        )
        
        self.embedding_model = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_PATH,
            model_kwargs={"device": DEVICE},
            encode_kwargs={"normalize_embeddings": True}
        )
        
        self.loader = DocumentLoader()
        self.preprocessor = TextPreprocessor()
        self.splitter = TextSplitter()
    
    def _generate_chunk_id(self, doc_source: str, content: str, index: int) -> str:
        """生成 Chunk ID"""
        content_hash = self.update_manager.compute_content_hash(content)
        return f"{doc_source}#{content_hash}#{index}"
    
    def _get_vectorstore(self) -> Optional[Chroma]:
        """获取或创建向量存储"""
        if os.path.exists(self.vectorstore_path) and os.listdir(self.vectorstore_path):
            return Chroma(
                persist_directory=self.vectorstore_path,
                embedding_function=self.embedding_model,
                collection_name="document_collection"
            )
        return None
    
    def _delete_documents_by_source(self, vectorstore: Chroma, source: str) -> bool:
        """根据源删除向量存储中的文档"""
        try:
            vectorstore._collection.delete(where={"source": source})
            return True
        except Exception as e:
            print(f"删除文档失败 {source}: {e}")
            return False
    
    def _delete_chunks_by_ids(self, vectorstore: Chroma, chunk_ids: List[str]) -> bool:
        """根据 ID 删除 Chunk"""
        try:
            if chunk_ids:
                vectorstore._collection.delete(ids=chunk_ids)
            return True
        except Exception as e:
            print(f"删除 Chunk 失败：{e}")
            return False
    
    def _load_and_process_documents(self, file_paths: List[str]) -> List[Document]:
        """加载并处理文档"""
        all_documents = []
        
        for file_path in file_paths:
            if os.path.exists(file_path):
                docs = self.loader.load(file_path)
                all_documents.extend(docs)
                print(f"  加载：{os.path.basename(file_path)} ({len(docs)} 个文档)")
            else:
                print(f"  跳过（文件不存在）: {file_path}")
        
        if not all_documents:
            return []
        
        processed_docs = self.preprocessor.preprocess(all_documents)
        split_docs = self.splitter.split_documents(processed_docs)
        
        print(f"  分割后：{len(split_docs)} 个文本块")
        return split_docs
    
    def update_chunk_strategy(self, file_paths: List[str]) -> Tuple[bool, Dict]:
        """Chunk 级增量更新策略"""
        print("\n" + "=" * 50)
        print("使用【Chunk 级增量更新策略】更新知识库")
        print("=" * 50)
        
        stats = {
            'processed_files': 0,
            'new_files': 0,
            'modified_files': 0,
            'unchanged_files': 0,
            'added_chunks': 0,
            'deleted_chunks': 0,
            'unchanged_chunks': 0,
            'errors': []
        }
        
        try:
            vectorstore = self._get_vectorstore()
            
            for file_path in tqdm(file_paths, desc="处理文件"):
                try:
                    source = os.path.basename(file_path)
                    stats['processed_files'] += 1
                    
                    if not self.update_manager.is_document_modified(file_path):
                        print(f"  跳过未变更的文档：{source}")
                        stats['unchanged_files'] += 1
                        continue
                    
                    split_docs = self._load_and_process_documents([file_path])
                    if not split_docs:
                        stats['errors'].append(f"无法加载文档：{source}")
                        continue
                    
                    old_doc_info = self.update_manager.get_document_info(source)
                    old_chunk_ids = set(old_doc_info.chunk_ids) if old_doc_info else set()
                    
                    new_chunk_ids = []
                    chunks_to_add = []
                    current_chunk_hashes = set()
                    
                    for idx, doc in enumerate(split_docs):
                        chunk_id = self._generate_chunk_id(source, doc.page_content, idx)
                        new_chunk_ids.append(chunk_id)
                        current_chunk_hashes.add(chunk_id)
                        
                        existing_chunk = self.update_manager.get_chunk_info(chunk_id)
                        if not existing_chunk:
                            doc.metadata['chunk_id'] = chunk_id
                            doc.metadata['doc_source'] = source
                            chunks_to_add.append(doc)
                            self.update_manager.update_chunk_info(
                                chunk_id, source, doc.page_content, doc.metadata
                            )
                            stats['added_chunks'] += 1
                        else:
                            stats['unchanged_chunks'] += 1
                    
                    chunks_to_delete = old_chunk_ids - current_chunk_hashes
                    if chunks_to_delete:
                        if vectorstore:
                            self._delete_chunks_by_ids(vectorstore, list(chunks_to_delete))
                        self.update_manager.remove_chunks(list(chunks_to_delete))
                        stats['deleted_chunks'] += len(chunks_to_delete)
                    
                    if chunks_to_add:
                        if vectorstore is None:
                            vectorstore = Chroma.from_documents(
                                chunks_to_add,
                                self.embedding_model,
                                persist_directory=self.vectorstore_path,
                                collection_name="document_collection"
                            )
                        else:
                            batch_size = 100
                            for i in range(0, len(chunks_to_add), batch_size):
                                batch = chunks_to_add[i:i + batch_size]
                                vectorstore.add_documents(batch)
                    
                    self.update_manager.update_document_info(source, file_path, new_chunk_ids)
                    
                    if old_doc_info:
                        stats['modified_files'] += 1
                        print(f"  更新文档：{source} (+{len(chunks_to_add)} chunks, -{len(chunks_to_delete)} chunks)")
                    else:
                        stats['new_files'] += 1
                        print(f"  新增文档：{source} (+{len(chunks_to_add)} chunks)")
                        
                except Exception as e:
                    error_msg = f"处理文件失败 {file_path}: {str(e)}"
                    print(f"  错误：{error_msg}")
                    stats['errors'].append(error_msg)
            
            self.update_manager._save_metadata()
            
            print("\n" + "=" * 50)
            print("更新完成!")
            print(f"处理文件：{stats['processed_files']}")
            print(f"  - 新增：{stats['new_files']}")
            print(f"  - 修改：{stats['modified_files']}")
            print(f"  - 未变更：{stats['unchanged_files']}")
            print(f"文本块变化:")
            print(f"  - 新增：{stats['added_chunks']}")
            print(f"  - 删除：{stats['deleted_chunks']}")
            print(f"  - 未变更：{stats['unchanged_chunks']}")
            if stats['errors']:
                print(f"错误：{len(stats['errors'])} 个")
            print("=" * 50)
            
            return True, stats
            
        except Exception as e:
            print(f"\n更新失败：{str(e)}")
            import traceback
            traceback.print_exc()
            return False, stats
    
    def update_overwrite_strategy(self, file_paths: List[str]) -> Tuple[bool, Dict]:
        """文档级覆盖更新策略"""
        print("\n" + "=" * 50)
        print("使用【文档级覆盖更新策略】更新知识库")
        print("=" * 50)
        
        stats = {
            'processed_files': 0,
            'new_files': 0,
            'updated_files': 0,
            'unchanged_files': 0,
            'deleted_chunks': 0,
            'added_chunks': 0,
            'errors': []
        }
        
        try:
            vectorstore = self._get_vectorstore()
            
            for file_path in tqdm(file_paths, desc="处理文件"):
                try:
                    source = os.path.basename(file_path)
                    stats['processed_files'] += 1
                    
                    if not self.update_manager.is_document_modified(file_path):
                        print(f"  跳过未变更的文档：{source}")
                        stats['unchanged_files'] += 1
                        continue
                    
                    split_docs = self._load_and_process_documents([file_path])
                    if not split_docs:
                        stats['errors'].append(f"无法加载文档：{source}")
                        continue
                    
                    old_doc_info = self.update_manager.get_document_info(source)
                    if old_doc_info and vectorstore:
                        self._delete_documents_by_source(vectorstore, source)
                        removed_chunks = self.update_manager.remove_document(source)
                        stats['deleted_chunks'] += len(removed_chunks)
                        print(f"  删除旧版本：{source} ({len(removed_chunks)} chunks)")
                    
                    new_chunk_ids = []
                    for idx, doc in enumerate(split_docs):
                        chunk_id = self._generate_chunk_id(source, doc.page_content, idx)
                        new_chunk_ids.append(chunk_id)
                        doc.metadata['chunk_id'] = chunk_id
                        doc.metadata['doc_source'] = source
                        self.update_manager.update_chunk_info(
                            chunk_id, source, doc.page_content, doc.metadata
                        )
                    
                    if split_docs:
                        if vectorstore is None:
                            vectorstore = Chroma.from_documents(
                                split_docs,
                                self.embedding_model,
                                persist_directory=self.vectorstore_path,
                                collection_name="document_collection"
                            )
                        else:
                            batch_size = 100
                            for i in range(0, len(split_docs), batch_size):
                                batch = split_docs[i:i + batch_size]
                                vectorstore.add_documents(batch)
                        
                        stats['added_chunks'] += len(split_docs)
                    
                    self.update_manager.update_document_info(source, file_path, new_chunk_ids)
                    
                    if old_doc_info:
                        stats['updated_files'] += 1
                        print(f"  更新文档：{source} ({len(split_docs)} chunks)")
                    else:
                        stats['new_files'] += 1
                        print(f"  新增文档：{source} ({len(split_docs)} chunks)")
                        
                except Exception as e:
                    error_msg = f"处理文件失败 {file_path}: {str(e)}"
                    print(f"  错误：{error_msg}")
                    stats['errors'].append(error_msg)
            
            self.update_manager._save_metadata()
            
            print("\n" + "=" * 50)
            print("更新完成!")
            print(f"处理文件：{stats['processed_files']}")
            print(f"  - 新增：{stats['new_files']}")
            print(f"  - 更新：{stats['updated_files']}")
            print(f"  - 未变更：{stats['unchanged_files']}")
            print(f"文本块变化:")
            print(f"  - 新增：{stats['added_chunks']}")
            print(f"  - 删除：{stats['deleted_chunks']}")
            if stats['errors']:
                print(f"错误：{len(stats['errors'])} 个")
            print("=" * 50)
            
            return True, stats
            
        except Exception as e:
            print(f"\n更新失败：{str(e)}")
            import traceback
            traceback.print_exc()
            return False, stats
    
    def update(self, file_paths: List[str], strategy: UpdateStrategy = None) -> Tuple[bool, Dict]:
        """更新文档
        
        Args:
            file_paths: 文件路径列表
            strategy: 更新策略（默认使用初始化时指定的策略）
            
        Returns:
            Tuple[bool, Dict]: (是否成功，统计信息)
        """
        if strategy is None:
            strategy = self.strategy
        
        if strategy == UpdateStrategy.CHUNK_UPDATE:
            return self.update_chunk_strategy(file_paths)
        else:
            return self.update_overwrite_strategy(file_paths)
    
    def get_status(self) -> Dict:
        """获取更新状态"""
        return {
            'total_documents': len(self.update_manager.documents),
            'total_chunks': len(self.update_manager.chunks),
            'documents': [
                {
                    'source': source,
                    'version': info.version,
                    'chunk_count': info.chunk_count,
                    'updated_at': info.updated_at
                }
                for source, info in self.update_manager.documents.items()
            ]
        }
    
    def verify_consistency(self) -> Tuple[bool, List[str]]:
        """验证数据一致性"""
        issues = []
        
        try:
            vectorstore = self._get_vectorstore()
            if vectorstore is None:
                return True, []
            
            collection_count = vectorstore._collection.count()
            metadata_chunk_count = len(self.update_manager.chunks)
            
            if metadata_chunk_count == 0 and collection_count > 0:
                issues.append(
                    f"提示：检测到已有向量存储包含 {collection_count} 个文档，"
                    f"但元数据为空。这是正常的首次使用提示。"
                )
            elif collection_count != metadata_chunk_count:
                issues.append(
                    f"提示：向量存储共有 {collection_count} 个文档，"
                    f"当前元数据追踪 {metadata_chunk_count} 个文本块。"
                )
            
            for source, doc_info in self.update_manager.documents.items():
                missing_chunks = [
                    chunk_id for chunk_id in doc_info.chunk_ids 
                    if chunk_id not in self.update_manager.chunks
                ]
                if missing_chunks:
                    issues.append(
                        f"错误：文档 {source} 引用了不存在的 Chunk: {missing_chunks}"
                    )
            
            for chunk_id, chunk_info in self.update_manager.chunks.items():
                if chunk_info.doc_source not in self.update_manager.documents:
                    issues.append(
                        f"错误：Chunk {chunk_id} 引用了不存在的文档：{chunk_info.doc_source}"
                    )
            
            serious_issues = [i for i in issues if i.startswith("错误:")]
            return len(serious_issues) == 0, issues
            
        except Exception as e:
            issues.append(f"验证过程出错：{str(e)}")
            return False, issues
