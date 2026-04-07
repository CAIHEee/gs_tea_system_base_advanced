import json
import re

def clean_text(text):
    """去除文本中的特殊符号"""
    if not isinstance(text, str):
        return text
    
    # 去除多余空白字符
    text = text.strip()
    
    # 替换特殊符号为空
    # 这里可以根据需要添加更多需要去除的符号
    special_chars = ['\u200b', '\u200c', '\u200d', '\ufeff', '\xa0']
    for char in special_chars:
        text = text.replace(char, '')
    
    # 去除多余的空格
    text = re.sub(r'\s+', ' ', text)
    
    return text

def clean_qa_data(input_file, output_file):
    """清洗QA数据"""
    
    # 读取原始文件
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    result = []
    
    # 遍历message数组
    for item in data.get('message', []):
        try:
            # 解析每个JSON字符串
            qa_item = json.loads(item)
            
            # 清洗问题和答案
            cleaned_q = [clean_text(q) for q in qa_item.get('q', [])]
            cleaned_a = clean_text(qa_item.get('a', ''))
            
            # 构建清洗后的数据
            cleaned_item = {
                'q': cleaned_q,
                'a': cleaned_a
            }
            
            result.append(cleaned_item)
            
        except json.JSONDecodeError as e:
            print(f"解析JSON失败: {e}")
            continue
    
    # 输出清洗后的数据
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"清洗完成! 共处理 {len(result)} 条数据")
    print(f"输出文件: {output_file}")
    
    return result

if __name__ == '__main__':
    input_file = r'c:\Users\伴誓\Desktop\茶多QA对\tea_QA.txt'
    output_file = r'c:\Users\伴誓\Desktop\茶多QA对\tea_QA_cleaned.json'
    
    result = clean_qa_data(input_file, output_file)
    
    # 打印前2条数据作为示例
    print("\n示例数据:")
    print(json.dumps(result[:2], ensure_ascii=False, indent=2))
