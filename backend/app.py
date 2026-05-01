from flask import Flask, request, jsonify, send_file, make_response
from flask_cors import CORS
import pandas as pd
import io
import uuid
import json
import urllib.parse
import zipfile
import requests
import math
from PyPDF2 import PdfReader, PdfWriter, PdfMerger
from PyPDF2._encryption import PasswordType
from PIL import Image, ImageDraw, ImageFont

app = Flask(__name__)
CORS(app)

class ConversionJob:
    def __init__(self):
        self.jobs = {}
    
    def create_job(self, file_id):
        job_id = str(uuid.uuid4())
        self.jobs[job_id] = {
            'file_id': file_id,
            'status': 'pending',
            'progress': 0,
            'error': None,
            'result': None
        }
        return job_id
    
    def update_progress(self, job_id, progress):
        if job_id in self.jobs:
            self.jobs[job_id]['progress'] = progress
    
    def set_status(self, job_id, status, error=None, result=None):
        if job_id in self.jobs:
            self.jobs[job_id]['status'] = status
            if error:
                self.jobs[job_id]['error'] = error
            if result:
                self.jobs[job_id]['result'] = result
    
    def get_job(self, job_id):
        return self.jobs.get(job_id, None)
    
    def remove_job(self, job_id):
        if job_id in self.jobs:
            del self.jobs[job_id]

conversion_jobs = ConversionJob()
file_storage = {}

def excel_to_csv(file_data):
    df = pd.read_excel(io.BytesIO(file_data))
    output = io.StringIO()
    df.to_csv(output, index=False, encoding='utf-8')
    return output.getvalue().encode('utf-8')

def csv_to_excel(file_data):
    df = pd.read_csv(io.BytesIO(file_data))
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
    output.seek(0)
    return output.getvalue()

def excel_to_json(file_data):
    df = pd.read_excel(io.BytesIO(file_data))
    return df.to_json(orient='records', force_ascii=False, indent=2).encode('utf-8')

def json_to_excel(file_data):
    data = json.load(io.BytesIO(file_data))
    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
    output.seek(0)
    return output.getvalue()

def csv_to_json(file_data):
    df = pd.read_csv(io.BytesIO(file_data))
    return df.to_json(orient='records', force_ascii=False, indent=2).encode('utf-8')

def json_to_csv(file_data):
    data = json.load(io.BytesIO(file_data))
    df = pd.DataFrame(data)
    output = io.StringIO()
    df.to_csv(output, index=False, encoding='utf-8')
    return output.getvalue().encode('utf-8')

def pdf_to_text(file_data):
    pdf_reader = PdfReader(io.BytesIO(file_data))
    text = ""
    for page in pdf_reader.pages:
        text += page.extract_text() + "\n"
    return text.encode('utf-8')

def pdf_merge(file_ids):
    merger = PdfMerger()
    for file_id in file_ids:
        if file_id in file_storage:
            file_data = file_storage[file_id]['content']
            merger.append(io.BytesIO(file_data))
    
    output = io.BytesIO()
    merger.write(output)
    merger.close()
    output.seek(0)
    return output.getvalue()

def pdf_extract_pages(file_data, pages, extract_all=False):
    pdf_reader = PdfReader(io.BytesIO(file_data))
    total_pages = len(pdf_reader.pages)
    
    if extract_all:
        outputs = []
        for i in range(total_pages):
            pdf_writer = PdfWriter()
            pdf_writer.add_page(pdf_reader.pages[i])
            output = io.BytesIO()
            pdf_writer.write(output)
            output.seek(0)
            outputs.append({
                'page_num': i + 1,
                'content': output.getvalue()
            })
        return outputs
    else:
        pdf_writer = PdfWriter()
        for page_num in pages:
            if 1 <= page_num <= total_pages:
                pdf_writer.add_page(pdf_reader.pages[page_num - 1])
        
        output = io.BytesIO()
        pdf_writer.write(output)
        output.seek(0)
        return output.getvalue()

def pdf_delete_pages(file_data, pages):
    pdf_reader = PdfReader(io.BytesIO(file_data))
    total_pages = len(pdf_reader.pages)
    pdf_writer = PdfWriter()
    
    for i in range(total_pages):
        if (i + 1) not in pages:
            pdf_writer.add_page(pdf_reader.pages[i])
    
    output = io.BytesIO()
    pdf_writer.write(output)
    output.seek(0)
    return output.getvalue()

def pdf_encrypt(file_data, password):
    pdf_reader = PdfReader(io.BytesIO(file_data))
    pdf_writer = PdfWriter()
    
    for page in pdf_reader.pages:
        pdf_writer.add_page(page)
    
    pdf_writer.encrypt(password)
    output = io.BytesIO()
    pdf_writer.write(output)
    output.seek(0)
    return output.getvalue()

def pdf_decrypt(file_data, password):
    pdf_reader = PdfReader(io.BytesIO(file_data))
    
    if pdf_reader.is_encrypted:
        password_type = pdf_reader.decrypt(password)
        if password_type == PasswordType.NOT_DECRYPTED:
            raise ValueError("密码错误，无法解密PDF")
    
    pdf_writer = PdfWriter()
    for page in pdf_reader.pages:
        pdf_writer.add_page(page)
    
    output = io.BytesIO()
    pdf_writer.write(output)
    output.seek(0)
    return output.getvalue()

def get_ai_config_value(ai_config, key, default=None):
    snake_case = key
    camel_case = ''.join([key.split('_')[0]] + [word.capitalize() for word in key.split('_')[1:]])
    
    if snake_case in ai_config:
        return ai_config[snake_case]
    if camel_case in ai_config:
        return ai_config[camel_case]
    return default

def call_ai_api(provider, api_url, api_key, model, text):
    headers = {
        'Content-Type': 'application/json',
    }
    
    summary_prompt = f"请用中文为以下内容生成一个简洁明了的摘要，重点突出主要观点和关键信息：\n\n{text}"
    
    if provider == 'openai':
        headers['Authorization'] = f'Bearer {api_key}'
        url = api_url if api_url else 'https://api.openai.com/v1/chat/completions'
        payload = {
            'model': model if model else 'gpt-3.5-turbo',
            'messages': [
                {'role': 'user', 'content': summary_prompt}
            ],
            'max_tokens': 1000,
            'temperature': 0.7
        }
    elif provider == 'anthropic':
        headers['x-api-key'] = api_key
        headers['anthropic-version'] = '2023-06-01'
        url = api_url if api_url else 'https://api.anthropic.com/v1/messages'
        payload = {
            'model': model if model else 'claude-3-opus-20240229',
            'max_tokens': 1024,
            'messages': [
                {'role': 'user', 'content': summary_prompt}
            ]
        }
    elif provider == 'azure':
        headers['api-key'] = api_key
        url = api_url
        payload = {
            'messages': [
                {'role': 'user', 'content': summary_prompt}
            ],
            'max_tokens': 1000,
            'temperature': 0.7
        }
    else:
        headers['Authorization'] = f'Bearer {api_key}'
        url = api_url
        payload = {
            'model': model,
            'messages': [
                {'role': 'user', 'content': summary_prompt}
            ],
            'max_tokens': 1000,
            'temperature': 0.7
        }
    
    response = requests.post(url, headers=headers, json=payload, timeout=120)
    response.raise_for_status()
    
    result = response.json()
    
    if provider == 'anthropic':
        return result.get('content', [{}])[0].get('text', '')
    else:
        return result.get('choices', [{}])[0].get('message', {}).get('content', '')

def truncate_text_for_context(text, max_tokens=4000):
    approx_chars_per_token = 1.5
    max_chars = int(max_tokens * approx_chars_per_token)
    
    if len(text) <= max_chars:
        return text
    
    return text[:max_chars] + "\n\n[内容已截断]"

def pdf_ai_summarize(file_data, ai_config):
    pdf_reader = PdfReader(io.BytesIO(file_data))
    text = ""
    for page in pdf_reader.pages:
        extracted_text = page.extract_text()
        if extracted_text:
            text += extracted_text + "\n"
    
    if not text.strip():
        raise ValueError("无法从PDF中提取文字内容")
    
    truncated_text = truncate_text_for_context(text)
    
    summary = call_ai_api(
        provider=get_ai_config_value(ai_config, 'provider', 'openai'),
        api_url=get_ai_config_value(ai_config, 'api_url'),
        api_key=get_ai_config_value(ai_config, 'api_key'),
        model=get_ai_config_value(ai_config, 'model'),
        text=truncated_text
    )
    
    return {
        'original_text': text,
        'summary': summary,
        'page_count': len(pdf_reader.pages)
    }

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    filename = file.filename
    if hasattr(file, 'filename_encoded') and file.filename_encoded:
        filename = urllib.parse.unquote(file.filename_encoded)
    
    file_id = str(uuid.uuid4())
    file_storage[file_id] = {
        'filename': filename,
        'content': file.read()
    }
    
    return jsonify({
        'file_id': file_id,
        'filename': filename
    })

@app.route('/api/convert', methods=['POST'])
def convert_file():
    data = request.json
    file_id = data.get('file_id')
    conversion_type = data.get('conversion_type')
    
    if not file_id or not conversion_type:
        return jsonify({'error': 'Missing required parameters'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': 'File not found'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = None
        output_extension = ''
        output_mime_type = ''
        
        if conversion_type == 'excel_to_csv':
            result = excel_to_csv(file_data)
            output_extension = 'csv'
            output_mime_type = 'text/csv'
        elif conversion_type == 'csv_to_excel':
            result = csv_to_excel(file_data)
            output_extension = 'xlsx'
            output_mime_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        elif conversion_type == 'excel_to_json':
            result = excel_to_json(file_data)
            output_extension = 'json'
            output_mime_type = 'application/json'
        elif conversion_type == 'json_to_excel':
            result = json_to_excel(file_data)
            output_extension = 'xlsx'
            output_mime_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        elif conversion_type == 'csv_to_json':
            result = csv_to_json(file_data)
            output_extension = 'json'
            output_mime_type = 'application/json'
        elif conversion_type == 'json_to_csv':
            result = json_to_csv(file_data)
            output_extension = 'csv'
            output_mime_type = 'text/csv'
        elif conversion_type == 'pdf_to_text':
            result = pdf_to_text(file_data)
            output_extension = 'txt'
            output_mime_type = 'text/plain'
        else:
            return jsonify({'error': 'Invalid conversion type'}), 400
        
        conversion_jobs.update_progress(job_id, 70)
        
        base_filename = filename.rsplit('.', 1)[0] if '.' in filename else filename
        output_filename = f"{base_filename}.{output_extension}"
        
        conversion_jobs.update_progress(job_id, 90)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': output_filename,
            'content': result,
            'mime_type': output_mime_type
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/job/<job_id>', methods=['GET'])
def get_job_status(job_id):
    job = conversion_jobs.get_job(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    
    response = {
        'job_id': job_id,
        'status': job['status'],
        'progress': job['progress'],
        'error': job['error']
    }
    
    if job['status'] == 'completed' and job.get('result'):
        result = job['result']
        if 'content' not in result:
            response['result'] = result
    
    return jsonify(response)

@app.route('/api/download/<job_id>', methods=['GET'])
def download_file(job_id):
    job = conversion_jobs.get_job(job_id)
    if not job or job['status'] != 'completed' or not job['result']:
        return jsonify({'error': 'Result not available'}), 404
    
    result = job['result']
    
    if result.get('multiple', False) and 'files' in result:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for file_item in result['files']:
                zip_file.writestr(file_item['filename'], file_item['content'])
        
        zip_buffer.seek(0)
        conversion_jobs.remove_job(job_id)
        
        zip_filename = 'pdf_pages.zip'
        encoded_filename = urllib.parse.quote(zip_filename, safe='')
        
        response = make_response(send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name=zip_filename
        ))
        
        response.headers['Content-Disposition'] = f"attachment; filename*=UTF-8''{encoded_filename}"
        
        return response
    else:
        file_bytes = io.BytesIO(result['content'])
        
        conversion_jobs.remove_job(job_id)
        
        filename = result['filename']
        encoded_filename = urllib.parse.quote(filename, safe='')
        
        response = make_response(send_file(
            file_bytes,
            mimetype=result['mime_type'],
            as_attachment=True,
            download_name=filename
        ))
        
        response.headers['Content-Disposition'] = f"attachment; filename*=UTF-8''{encoded_filename}"
        
        return response

@app.route('/api/cleanup/<file_id>', methods=['DELETE'])
def cleanup_file(file_id):
    if file_id in file_storage:
        del file_storage[file_id]
    return jsonify({'status': 'ok'})

@app.route('/api/pdf/merge', methods=['POST'])
def pdf_merge_api():
    data = request.json
    file_ids = data.get('file_ids', [])
    
    if not file_ids or len(file_ids) < 2:
        return jsonify({'error': '至少需要2个PDF文件进行合并'}), 400
    
    for file_id in file_ids:
        if file_id not in file_storage:
            return jsonify({'error': f'文件 {file_id} 不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_ids[0])
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        conversion_jobs.update_progress(job_id, 30)
        
        result = pdf_merge(file_ids)
        
        conversion_jobs.update_progress(job_id, 70)
        
        first_filename = file_storage[file_ids[0]]['filename']
        base_filename = first_filename.rsplit('.', 1)[0] if '.' in first_filename else first_filename
        output_filename = f"{base_filename}_merged.pdf"
        
        conversion_jobs.update_progress(job_id, 90)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': output_filename,
            'content': result,
            'mime_type': 'application/pdf'
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/pdf/extract', methods=['POST'])
def pdf_extract_api():
    data = request.json
    file_id = data.get('file_id')
    pages = data.get('pages', [])
    extract_all = data.get('extract_all', False)
    
    if not file_id:
        return jsonify({'error': '缺少文件ID'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = pdf_extract_pages(file_data, pages, extract_all)
        
        conversion_jobs.update_progress(job_id, 70)
        
        base_filename = filename.rsplit('.', 1)[0] if '.' in filename else filename
        
        if extract_all and isinstance(result, list):
            outputs = []
            for item in result:
                outputs.append({
                    'filename': f"{base_filename}_page_{item['page_num']}.pdf",
                    'content': item['content'],
                    'mime_type': 'application/pdf'
                })
            
            conversion_jobs.set_status(job_id, 'completed', result={
                'multiple': True,
                'files': outputs
            })
        else:
            output_filename = f"{base_filename}_extracted.pdf"
            
            conversion_jobs.set_status(job_id, 'completed', result={
                'filename': output_filename,
                'content': result,
                'mime_type': 'application/pdf'
            })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/pdf/delete', methods=['POST'])
def pdf_delete_api():
    data = request.json
    file_id = data.get('file_id')
    pages = data.get('pages', [])
    
    if not file_id or not pages:
        return jsonify({'error': '缺少必要参数'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = pdf_delete_pages(file_data, pages)
        
        conversion_jobs.update_progress(job_id, 70)
        
        base_filename = filename.rsplit('.', 1)[0] if '.' in filename else filename
        output_filename = f"{base_filename}_deleted.pdf"
        
        conversion_jobs.update_progress(job_id, 90)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': output_filename,
            'content': result,
            'mime_type': 'application/pdf'
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/pdf/encrypt', methods=['POST'])
def pdf_encrypt_api():
    data = request.json
    file_id = data.get('file_id')
    password = data.get('password')
    
    if not file_id or not password:
        return jsonify({'error': '缺少必要参数'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = pdf_encrypt(file_data, password)
        
        conversion_jobs.update_progress(job_id, 70)
        
        base_filename = filename.rsplit('.', 1)[0] if '.' in filename else filename
        output_filename = f"{base_filename}_encrypted.pdf"
        
        conversion_jobs.update_progress(job_id, 90)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': output_filename,
            'content': result,
            'mime_type': 'application/pdf'
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/pdf/decrypt', methods=['POST'])
def pdf_decrypt_api():
    data = request.json
    file_id = data.get('file_id')
    password = data.get('password')
    
    if not file_id or not password:
        return jsonify({'error': '缺少必要参数'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = pdf_decrypt(file_data, password)
        
        conversion_jobs.update_progress(job_id, 70)
        
        base_filename = filename.rsplit('.', 1)[0] if '.' in filename else filename
        output_filename = f"{base_filename}_decrypted.pdf"
        
        conversion_jobs.update_progress(job_id, 90)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': output_filename,
            'content': result,
            'mime_type': 'application/pdf'
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/pdf/info/<file_id>', methods=['GET'])
def pdf_info_api(file_id):
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    try:
        file_data = file_storage[file_id]['content']
        pdf_reader = PdfReader(io.BytesIO(file_data))
        
        info = {
            'page_count': len(pdf_reader.pages),
            'is_encrypted': pdf_reader.is_encrypted
        }
        
        return jsonify(info)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/pdf/ai_summarize', methods=['POST'])
def pdf_ai_summarize_api():
    data = request.json
    file_id = data.get('file_id')
    ai_config = data.get('ai_config', {})
    
    if not file_id:
        return jsonify({'error': '缺少文件ID'}), 400
    
    api_key = get_ai_config_value(ai_config, 'api_key')
    if not api_key:
        return jsonify({'error': '缺少API密钥'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = pdf_ai_summarize(file_data, ai_config)
        
        conversion_jobs.update_progress(job_id, 100)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'summary': result['summary'],
            'original_text': result['original_text'],
            'page_count': result['page_count']
        })
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

def image_compress(file_data, quality, original_filename):
    img = Image.open(io.BytesIO(file_data))
    img = img.convert('RGB') if img.mode == 'RGBA' else img
    
    output = io.BytesIO()
    img.save(output, format='JPEG', quality=quality, optimize=True)
    output.seek(0)
    
    base_filename = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
    output_filename = f"{base_filename}_compressed.jpg"
    
    return {
        'filename': output_filename,
        'content': output.getvalue(),
        'mime_type': 'image/jpeg'
    }

def image_stitch(file_ids, stitch_mode, target_width, target_height):
    images = []
    filenames = []
    
    try:
        resample_method = Image.Resampling.LANCZOS
    except AttributeError:
        resample_method = Image.LANCZOS
    
    for file_id in file_ids:
        if file_id in file_storage:
            file_data = file_storage[file_id]['content']
            filename = file_storage[file_id]['filename']
            img = Image.open(io.BytesIO(file_data))
            img_resized = img.resize((target_width, target_height), resample_method)
            images.append(img_resized)
            filenames.append(filename)
    
    if not images:
        raise ValueError("没有有效的图片文件")
    
    if stitch_mode == 'horizontal':
        total_width = target_width * len(images)
        total_height = target_height
        result = Image.new('RGB', (total_width, total_height), (255, 255, 255))
        
        for i, img in enumerate(images):
            result.paste(img, (i * target_width, 0))
        
        suffix = 'horizontal'
    elif stitch_mode == 'vertical':
        total_width = target_width
        total_height = target_height * len(images)
        result = Image.new('RGB', (total_width, total_height), (255, 255, 255))
        
        for i, img in enumerate(images):
            result.paste(img, (0, i * target_height))
        
        suffix = 'vertical'
    elif stitch_mode == 'grid':
        grid_size = 3
        while grid_size * grid_size < len(images):
            grid_size += 1
        
        total_width = target_width * grid_size
        total_height = target_height * grid_size
        result = Image.new('RGB', (total_width, total_height), (255, 255, 255))
        
        for i, img in enumerate(images):
            row = i // grid_size
            col = i % grid_size
            result.paste(img, (col * target_width, row * target_height))
        
        suffix = 'grid'
    else:
        raise ValueError(f"不支持的拼接模式: {stitch_mode}")
    
    output = io.BytesIO()
    result.save(output, format='PNG')
    output.seek(0)
    
    base_filename = filenames[0].rsplit('.', 1)[0] if '.' in filenames[0] else filenames[0]
    output_filename = f"{base_filename}_stitched_{suffix}.png"
    
    return {
        'filename': output_filename,
        'content': output.getvalue(),
        'mime_type': 'image/png'
    }

def image_convert_format(file_data, output_format, original_filename):
    img = Image.open(io.BytesIO(file_data))
    
    if output_format == 'jpg' and img.mode == 'RGBA':
        background = Image.new('RGB', img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[3])
        img = background
    elif output_format == 'jpg' and img.mode != 'RGB':
        img = img.convert('RGB')
    
    output = io.BytesIO()
    
    if output_format == 'png':
        img.save(output, format='PNG')
        mime_type = 'image/png'
        extension = 'png'
    elif output_format == 'jpg':
        img.save(output, format='JPEG', quality=95)
        mime_type = 'image/jpeg'
        extension = 'jpg'
    elif output_format == 'webp':
        img.save(output, format='WebP', quality=95)
        mime_type = 'image/webp'
        extension = 'webp'
    else:
        raise ValueError(f"不支持的输出格式: {output_format}")
    
    output.seek(0)
    
    base_filename = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
    output_filename = f"{base_filename}.{extension}"
    
    return {
        'filename': output_filename,
        'content': output.getvalue(),
        'mime_type': mime_type
    }

def image_to_ascii(file_data, output_width, original_filename):
    ASCII_CHARS = ['@', '#', 'S', '%', '?', '*', '+', ';', ':', ',', '.']
    
    img = Image.open(io.BytesIO(file_data))
    
    original_width, original_height = img.size
    aspect_ratio = original_height / original_width
    output_height = int(output_width * aspect_ratio * 0.55)
    
    img = img.resize((output_width, output_height))
    img = img.convert('L')
    
    pixels = img.getdata()
    ascii_str = ''
    
    for pixel_value in pixels:
        char_index = int(pixel_value / 255 * (len(ASCII_CHARS) - 1))
        ascii_str += ASCII_CHARS[char_index]
    
    ascii_lines = [ascii_str[i:i+output_width] for i in range(0, len(ascii_str), output_width)]
    ascii_art = '\n'.join(ascii_lines)
    
    base_filename = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
    output_filename = f"{base_filename}_ascii.txt"
    
    return {
        'filename': output_filename,
        'content': ascii_art.encode('utf-8'),
        'mime_type': 'text/plain'
    }

def ascii_to_image(ascii_text, bg_color, text_color, font_size):
    if not ascii_text or ascii_text.strip() == '':
        raise ValueError("ASCII 文本不能为空")
    
    lines = ascii_text.split('\n')
    max_line_length = max(len(line) for line in lines) if lines else 0
    
    if max_line_length == 0:
        raise ValueError("ASCII 文本为空或无效")
    
    try:
        font = ImageFont.truetype("cour.ttf", font_size)
    except:
        try:
            font = ImageFont.truetype("Courier New.ttf", font_size)
        except:
            font = ImageFont.load_default()
    
    char_width = font.getbbox('X')[2] - font.getbbox('X')[0] if font.getbbox('X') else font_size * 0.6
    char_height = font.getbbox('X')[3] - font.getbbox('X')[1] if font.getbbox('X') else font_size * 1.2
    
    line_height = char_height * 1.2
    
    img_width = int(max_line_length * char_width) + 40
    img_height = int(len(lines) * line_height) + 40
    
    img = Image.new('RGB', (img_width, img_height), bg_color)
    draw = ImageDraw.Draw(img)
    
    y = 20
    for line in lines:
        draw.text((20, y), line, fill=text_color, font=font)
        y += line_height
    
    output = io.BytesIO()
    img.save(output, format='PNG')
    output.seek(0)
    
    return {
        'filename': 'ascii_art.png',
        'content': output.getvalue(),
        'mime_type': 'image/png'
    }

@app.route('/api/image/compress', methods=['POST'])
def image_compress_api():
    data = request.json
    file_id = data.get('file_id')
    quality = data.get('quality', 80)
    
    if not file_id:
        return jsonify({'error': '缺少文件ID'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = image_compress(file_data, quality, filename)
        
        conversion_jobs.update_progress(job_id, 70)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': result['filename'],
            'content': result['content'],
            'mime_type': result['mime_type']
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/image/stitch', methods=['POST'])
def image_stitch_api():
    data = request.json
    file_ids = data.get('file_ids', [])
    stitch_mode = data.get('stitch_mode', 'horizontal')
    target_width = data.get('target_width', 800)
    target_height = data.get('target_height', 600)
    
    if not file_ids or len(file_ids) < 2:
        return jsonify({'error': '至少需要2个图片文件进行拼接'}), 400
    
    for file_id in file_ids:
        if file_id not in file_storage:
            return jsonify({'error': f'文件 {file_id} 不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_ids[0])
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        conversion_jobs.update_progress(job_id, 30)
        
        result = image_stitch(file_ids, stitch_mode, target_width, target_height)
        
        conversion_jobs.update_progress(job_id, 70)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': result['filename'],
            'content': result['content'],
            'mime_type': result['mime_type']
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/image/convert', methods=['POST'])
def image_convert_api():
    data = request.json
    file_id = data.get('file_id')
    output_format = data.get('output_format', 'png')
    
    if not file_id:
        return jsonify({'error': '缺少文件ID'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = image_convert_format(file_data, output_format, filename)
        
        conversion_jobs.update_progress(job_id, 70)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': result['filename'],
            'content': result['content'],
            'mime_type': result['mime_type']
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/image/to_ascii', methods=['POST'])
def image_to_ascii_api():
    data = request.json
    file_id = data.get('file_id')
    output_width = data.get('output_width', 80)
    
    if not file_id:
        return jsonify({'error': '缺少文件ID'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = image_to_ascii(file_data, output_width, filename)
        
        conversion_jobs.update_progress(job_id, 70)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': result['filename'],
            'content': result['content'],
            'mime_type': result['mime_type']
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/image/ascii_to_image', methods=['POST'])
def ascii_to_image_api():
    data = request.json
    ascii_text = data.get('ascii_text', '')
    bg_color = data.get('bg_color', '#ffffff')
    text_color = data.get('text_color', '#000000')
    font_size = data.get('font_size', 12)
    
    if not ascii_text or ascii_text.strip() == '':
        return jsonify({'error': 'ASCII 文本不能为空'}), 400
    
    job_id = conversion_jobs.create_job('ascii_input')
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        conversion_jobs.update_progress(job_id, 30)
        
        result = ascii_to_image(ascii_text, bg_color, text_color, font_size)
        
        conversion_jobs.update_progress(job_id, 70)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': result['filename'],
            'content': result['content'],
            'mime_type': result['mime_type']
        })
        
        conversion_jobs.update_progress(job_id, 100)
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed'
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
