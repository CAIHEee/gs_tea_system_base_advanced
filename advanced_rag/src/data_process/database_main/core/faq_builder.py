"""
FAQ 向量库构建器

将 FAQ 问题向量化，答案存储在 metadata 中
支持两种格式：
1. 单个问题：{"question": "问题", "answer": "答案"}
2. 多个问题：{"questions": ["问法 1", "问法 2"], "answer": "答案"}
"""

import os
import json
import shutil
from typing import List, Dict, Optional
from tqdm import tqdm
from langchain_core.documents import Document
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

import sys
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from src.config.config import LOCAL_EMBEDDING_MODEL_PATH as EMBEDDING_MODEL_PATH, DEVICE, FAQ_VECTORSTORE_PATH


class FAQBuilder:
    """FAQ 向量库构建器"""
    
    def __init__(
        self, 
        faq_file_path: str,
        vectorstore_path: str = FAQ_VECTORSTORE_PATH,
        collection_name: str = "faq_collection"
    ):
        """初始化 FAQ 构建器
        
        Args:
            faq_file_path: FAQ JSON 文件路径
            vectorstore_path: FAQ 向量库存储路径
            collection_name: 集合名称
        """
        self.faq_file_path = faq_file_path
        self.vectorstore_path = vectorstore_path
        self.collection_name = collection_name
        
        self.embedding_model = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_PATH,
            model_kwargs={"device": DEVICE},
            encode_kwargs={"normalize_embeddings": True}
        )
    
    def load_faq_data(self) -> List[Dict]:
        """加载 FAQ 数据"""
        print(f"加载 FAQ 数据：{self.faq_file_path}")
        try:
            with open(self.faq_file_path, 'r', encoding='utf-8') as f:
                faq_data = json.load(f)
            print(f"成功加载 {len(faq_data)} 个 FAQ 条目")
            return faq_data
        except Exception as e:
            print(f"加载 FAQ 数据失败：{e}")
            return []
    
    def create_documents(self, faq_data: List[Dict]) -> List[Document]:
        """将 FAQ 数据转换为 Document 对象"""
        documents = []
        
        for idx, item in enumerate(tqdm(faq_data, desc="创建 FAQ 文档")):
            # 处理单个问题的情况（支持 question/q 和 answer/a 键）
            if 'question' in item or 'q' in item:
                question_raw = item.get('question', item.get('q', ''))
                answer = item.get('answer', item.get('a', '')).strip()
                
                if isinstance(question_raw, list):
                    # 如果 question 是列表，按多个问题处理
                    questions = [q.strip() for q in question_raw if q and isinstance(q, str)]
                    if questions and answer:
                        for q_idx, q in enumerate(questions):
                            doc = Document(
                                page_content=q,
                                metadata={
                                    'answer': answer,
                                    'question': q,
                                    'faq_id': idx,
                                    'question_index': q_idx,
                                    'source': 'faq_database'
                                }
                            )
                            documents.append(doc)
                elif isinstance(question_raw, str):
                    # 单个问题
                    question = question_raw.strip()
                    if question and answer:
                        doc = Document(
                            page_content=question,
                            metadata={
                                'answer': answer,
                                'question': question,
                                'faq_id': idx,
                                'source': 'faq_database'
                            }
                        )
                        documents.append(doc)
            
            # 处理多个问题的情况（支持 questions 键）
            elif 'questions' in item:
                questions = item.get('questions', [])
                answer = item.get('answer', item.get('a', '')).strip()
                
                if not questions or not answer:
                    continue
                
                for q_idx, question in enumerate(questions):
                    question = question.strip()
                    if not question:
                        continue
                    
                    doc = Document(
                        page_content=question,
                        metadata={
                            'answer': answer,
                            'question': question,
                            'faq_id': idx,
                            'question_index': q_idx,
                            'source': 'faq_database'
                        }
                    )
                    documents.append(doc)
        
        print(f"成功创建 {len(documents)} 个 FAQ 文档")
        return documents
    
    def build_vectorstore(self, documents: List[Document]) -> Chroma:
        """构建 FAQ 向量库"""
        print(f"开始构建 FAQ 向量库，共 {len(documents)} 个文档...")
        
        batch_size = 100
        
        if len(documents) > batch_size:
            vectorstore = None
            for i in tqdm(range(0, len(documents), batch_size), desc="构建 FAQ 向量索引", unit="批次"):
                batch = documents[i:i + batch_size]
                if vectorstore is None:
                    vectorstore = Chroma.from_documents(
                        batch,
                        self.embedding_model,
                        persist_directory=self.vectorstore_path,
                        collection_name=self.collection_name
                    )
                else:
                    vectorstore.add_documents(batch)
        else:
            vectorstore = Chroma.from_documents(
                documents,
                self.embedding_model,
                persist_directory=self.vectorstore_path,
                collection_name=self.collection_name
            )
        
        print(f"FAQ 向量库构建完成！存储路径：{self.vectorstore_path}")
        return vectorstore
    
    def build(self) -> Optional[Chroma]:
        """完整构建 FAQ 向量库"""
        print("=" * 50)
        print("开始构建 FAQ 向量库")
        print("=" * 50)
        
        faq_data = self.load_faq_data()
        if not faq_data:
            print("FAQ 数据为空，构建失败")
            return None
        
        documents = self.create_documents(faq_data)
        if not documents:
            print("没有有效的 FAQ 文档，构建失败")
            return None
        
        vectorstore = self.build_vectorstore(documents)
        
        print("\n" + "=" * 50)
        print("FAQ 向量库构建完成!")
        print(f"FAQ 总数：{len(documents)}")
        print(f"存储路径：{self.vectorstore_path}")
        print("=" * 50)
        
        return vectorstore
    
    def rebuild(self) -> Optional[Chroma]:
        """重新构建 FAQ 向量库（先清空）"""
        if os.path.exists(self.vectorstore_path):
            print(f"清空现有向量库：{self.vectorstore_path}")
            shutil.rmtree(self.vectorstore_path)
        
        return self.build()
