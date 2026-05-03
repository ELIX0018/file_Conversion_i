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
import os
import tempfile
from PyPDF2 import PdfReader, PdfWriter, PdfMerger
from PyPDF2._encryption import PasswordType
from PIL import Image, ImageDraw, ImageFont
from pydub import AudioSegment
from bs4 import BeautifulSoup
import speech_recognition as sr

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
        else:
            response['result'] = {}
            if 'transcript' in result:
                response['result']['transcript'] = result['transcript']
            if 'audio_sources' in result:
                response['result']['audio_sources'] = result.get('audio_sources', [])
                response['result']['source_url'] = result.get('source_url', '')
    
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

def get_audio_format(filename):
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    format_map = {
        'mp3': 'mp3',
        'wav': 'wav',
        'ogg': 'ogg',
        'flac': 'flac',
        'm4a': 'm4a',
        'wma': 'wma',
        'aac': 'aac'
    }
    return format_map.get(ext, 'mp3')

def audio_merge(file_ids, output_format='mp3'):
    audio_segments = []
    filenames = []
    temp_files = []
    
    try:
        for file_id in file_ids:
            if file_id in file_storage:
                file_data = file_storage[file_id]['content']
                filename = file_storage[file_id]['filename']
                audio_format = get_audio_format(filename)
                
                temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=f'.{audio_format}')
                temp_file.write(file_data)
                temp_file_path = temp_file.name
                temp_file.close()
                temp_files.append(temp_file_path)
                
                audio = AudioSegment.from_file(temp_file_path, format=audio_format)
                audio_segments.append(audio)
                filenames.append(filename)
        
        if not audio_segments:
            raise ValueError("没有有效的音频文件")
        
        merged_audio = audio_segments[0]
        for i in range(1, len(audio_segments)):
            merged_audio += audio_segments[i]
        
        del audio_segments
        import gc
        gc.collect()
        
        temp_output = tempfile.NamedTemporaryFile(delete=False, suffix=f'.{output_format}')
        temp_output_path = temp_output.name
        temp_output.close()
        
        try:
            merged_audio.export(temp_output_path, format=output_format)
            with open(temp_output_path, 'rb') as f:
                result_data = f.read()
        finally:
            if os.path.exists(temp_output_path):
                try:
                    os.remove(temp_output_path)
                except:
                    pass
        
        base_filename = filenames[0].rsplit('.', 1)[0] if '.' in filenames[0] else filenames[0]
        output_filename = f"{base_filename}_merged.{output_format}"
        
        return {
            'filename': output_filename,
            'content': result_data,
            'mime_type': f'audio/{output_format}'
        }
    finally:
        import gc
        gc.collect()
        for temp_file_path in temp_files:
            if os.path.exists(temp_file_path):
                try:
                    os.remove(temp_file_path)
                except:
                    pass

def audio_channel_switch(file_data, filename, channel_mode):
    audio_format = get_audio_format(filename)
    output_format = audio_format if audio_format in ['mp3', 'wav', 'ogg'] else 'mp3'
    
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=f'.{audio_format}')
    temp_file.write(file_data)
    temp_file_path = temp_file.name
    temp_file.close()
    
    try:
        audio = AudioSegment.from_file(temp_file_path, format=audio_format)
        audio = audio.set_channels(2)
        frame_rate = audio.frame_rate
        sample_width = audio.sample_width
        
        if channel_mode == 'left':
            mono_channels = audio.split_to_mono()
            left = mono_channels[0]
            silent = AudioSegment.silent(duration=len(audio), frame_rate=frame_rate)
            silent = silent.set_frame_rate(frame_rate).set_sample_width(sample_width)
            result_audio = AudioSegment.from_mono_audiosegments(left, silent)
        elif channel_mode == 'right':
            mono_channels = audio.split_to_mono()
            right = mono_channels[1] if len(mono_channels) > 1 else mono_channels[0]
            silent = AudioSegment.silent(duration=len(audio), frame_rate=frame_rate)
            silent = silent.set_frame_rate(frame_rate).set_sample_width(sample_width)
            result_audio = AudioSegment.from_mono_audiosegments(silent, right)
        elif channel_mode == 'center':
            mono = audio.set_channels(1)
            result_audio = mono.set_channels(2)
        else:
            result_audio = audio
        
        result_audio = result_audio.set_frame_rate(frame_rate).set_sample_width(sample_width)
        
        del audio
        import gc
        gc.collect()
        
        temp_output = tempfile.NamedTemporaryFile(delete=False, suffix=f'.{output_format}')
        temp_output_path = temp_output.name
        temp_output.close()
        
        try:
            result_audio.export(temp_output_path, format=output_format)
            with open(temp_output_path, 'rb') as f:
                result_data = f.read()
        finally:
            if os.path.exists(temp_output_path):
                try:
                    os.remove(temp_output_path)
                except:
                    pass
        
        base_filename = filename.rsplit('.', 1)[0] if '.' in filename else filename
        output_filename = f"{base_filename}_{channel_mode}.{output_format}"
        
        return {
            'filename': output_filename,
            'content': result_data,
            'mime_type': f'audio/{output_format}'
        }
    finally:
        import gc
        gc.collect()
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except:
                pass

def audio_to_text(file_data, filename):
    audio_format = get_audio_format(filename)
    temp_files = []
    
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=f'.{audio_format}')
    temp_file.write(file_data)
    temp_file_path = temp_file.name
    temp_file.close()
    temp_files.append(temp_file_path)
    
    try:
        if audio_format != 'wav':
            audio = AudioSegment.from_file(temp_file_path, format=audio_format)
            wav_path = temp_file_path.rsplit('.', 1)[0] + '.wav'
            audio.export(wav_path, format='wav')
            temp_file_path = wav_path
            temp_files.append(wav_path)
            del audio
            import gc
            gc.collect()
        
        recognizer = sr.Recognizer()
        
        with sr.AudioFile(temp_file_path) as source:
            audio_data = recognizer.record(source)
        
        try:
            text = recognizer.recognize_sphinx(audio_data)
        except sr.UnknownValueError:
            text = "无法识别音频内容"
        except sr.RequestError as e:
            text = f"识别错误: {e}"
        
        base_filename = filename.rsplit('.', 1)[0] if '.' in filename else filename
        output_filename = f"{base_filename}_transcript.txt"
        
        return {
            'filename': output_filename,
            'content': text.encode('utf-8'),
            'mime_type': 'text/plain',
            'transcript': text
        }
    finally:
        import gc
        gc.collect()
        for file_path in temp_files:
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except:
                    pass

def extract_audio_from_url(url):
    from urllib.parse import urljoin, urlparse
    import re
    
    try:
        response = requests.get(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        audio_sources = []
        seen_urls = set()
        
        def normalize_url(src_url, base_url):
            if not src_url:
                return None
            src_url = src_url.strip()
            if not src_url:
                return None
            if src_url.startswith('//'):
                src_url = 'https:' + src_url
            elif not src_url.startswith('http'):
                src_url = urljoin(base_url, src_url)
            return src_url
        
        def add_audio_source(src_url, title, source_type):
            if src_url and src_url not in seen_urls:
                seen_urls.add(src_url)
                audio_sources.append({
                    'title': title or f"音频 {len(audio_sources) + 1}",
                    'url': src_url,
                    'type': source_type
                })
        
        for audio_tag in soup.find_all('audio'):
            src = audio_tag.get('src')
            if src:
                normalized_url = normalize_url(src, url)
                if normalized_url:
                    title = audio_tag.get('title', '') or audio_tag.get('name', '') or f"音频 {len(audio_sources) + 1}"
                    add_audio_source(normalized_url, title, 'audio_tag')
            
            for source_tag in audio_tag.find_all('source'):
                src = source_tag.get('src')
                if src:
                    normalized_url = normalize_url(src, url)
                    if normalized_url:
                        media_type = source_tag.get('type', '')
                        title = f"音频源 {len(audio_sources) + 1}"
                        if media_type:
                            title += f" ({media_type})"
                        add_audio_source(normalized_url, title, 'source_tag')
        
        for video_tag in soup.find_all('video'):
            src = video_tag.get('src')
            if src:
                normalized_url = normalize_url(src, url)
                if normalized_url:
                    title = video_tag.get('title', '') or video_tag.get('name', '') or f"视频音频 {len(audio_sources) + 1}"
                    add_audio_source(normalized_url, title, 'video_tag')
            
            for source_tag in video_tag.find_all('source'):
                src = source_tag.get('src')
                if src:
                    normalized_url = normalize_url(src, url)
                    if normalized_url:
                        media_type = source_tag.get('type', '')
                        title = f"视频音频源 {len(audio_sources) + 1}"
                        if media_type:
                            title += f" ({media_type})"
                        add_audio_source(normalized_url, title, 'video_source')
        
        audio_extensions = ['.mp3', '.wav', '.ogg', '.flac', '.m4a', '.aac', '.wma', '.opus', '.webm']
        for link in soup.find_all('a'):
            href = link.get('href')
            if href:
                for ext in audio_extensions:
                    if href.lower().endswith(ext):
                        normalized_url = normalize_url(href, url)
                        if normalized_url:
                            title = link.get_text(strip=True) or link.get('title', '') or f"音频链接 {len(audio_sources) + 1}"
                            add_audio_source(normalized_url, title, 'link')
                        break
        
        for meta_tag in soup.find_all('meta'):
            property_attr = meta_tag.get('property', '')
            name_attr = meta_tag.get('name', '')
            content = meta_tag.get('content', '')
            
            if content and (
                'audio' in property_attr.lower() or
                'music' in property_attr.lower() or
                'audio' in name_attr.lower() or
                'music' in name_attr.lower()
            ):
                for ext in audio_extensions:
                    if ext in content.lower():
                        normalized_url = normalize_url(content, url)
                        if normalized_url:
                            title = f"元数据音频 {len(audio_sources) + 1}"
                            add_audio_source(normalized_url, title, 'meta')
                        break
        
        for link_tag in soup.find_all('link'):
            href = link_tag.get('href', '')
            rel = link_tag.get('rel', [])
            
            if href:
                rel_str = str(rel).lower() if rel else ''
                if 'audio' in rel_str or 'music' in rel_str:
                    normalized_url = normalize_url(href, url)
                    if normalized_url:
                        title = f"链接音频 {len(audio_sources) + 1}"
                        add_audio_source(normalized_url, title, 'link_tag')
                
                for ext in audio_extensions:
                    if href.lower().endswith(ext):
                        normalized_url = normalize_url(href, url)
                        if normalized_url:
                            title = link_tag.get('title', '') or f"音频资源 {len(audio_sources) + 1}"
                            add_audio_source(normalized_url, title, 'link_tag')
                        break
        
        audio_patterns = [
            r'(?:["\'])(https?://[^\s"\']+\.(?:mp3|wav|ogg|flac|m4a|aac|wma|opus|webm))(?:["\'])',
            r'(?:["\'])([^\s"\']+\.(?:mp3|wav|ogg|flac|m4a|aac|wma|opus|webm))(?:["\'])'
        ]
        
        html_text = response.text
        for pattern in audio_patterns:
            matches = re.findall(pattern, html_text, re.IGNORECASE)
            for match in matches:
                if match:
                    normalized_url = normalize_url(match, url)
                    if normalized_url:
                        add_audio_source(normalized_url, f"嵌入音频 {len(audio_sources) + 1}", 'embedded')
        
        iframe_tags = soup.find_all('iframe')
        for iframe in iframe_tags:
            src = iframe.get('src', '')
            if src:
                src_lower = src.lower()
                if 'soundcloud' in src_lower or 'youtube' in src_lower or 'vimeo' in src_lower or 'audio' in src_lower or 'music' in src_lower:
                    normalized_url = normalize_url(src, url)
                    if normalized_url:
                        title = iframe.get('title', '') or f"嵌入播放器 {len(audio_sources) + 1}"
                        add_audio_source(normalized_url, title, 'iframe')
        
        return audio_sources
    except Exception as e:
        raise ValueError(f"解析网页失败: {str(e)}")

def download_audio_from_url(audio_url):
    try:
        response = requests.get(audio_url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }, timeout=60, stream=True)
        response.raise_for_status()
        
        content = response.content
        
        from urllib.parse import urlparse
        parsed_url = urlparse(audio_url)
        filename = os.path.basename(parsed_url.path)
        if not filename or '.' not in filename:
            content_type = response.headers.get('Content-Type', 'audio/mp3')
            ext_map = {
                'audio/mpeg': 'mp3',
                'audio/mp3': 'mp3',
                'audio/wav': 'wav',
                'audio/ogg': 'ogg',
                'audio/flac': 'flac',
                'audio/m4a': 'm4a',
                'audio/aac': 'aac'
            }
            ext = ext_map.get(content_type, 'mp3')
            filename = f"audio_download.{ext}"
        
        return {
            'filename': filename,
            'content': content,
            'mime_type': response.headers.get('Content-Type', 'audio/mp3')
        }
    except Exception as e:
        raise ValueError(f"下载音频失败: {str(e)}")

@app.route('/api/audio/merge', methods=['POST'])
def audio_merge_api():
    data = request.json
    file_ids = data.get('file_ids', [])
    output_format = data.get('output_format', 'mp3')
    
    if not file_ids or len(file_ids) < 2:
        return jsonify({'error': '至少需要2个音频文件进行拼接'}), 400
    
    for file_id in file_ids:
        if file_id not in file_storage:
            return jsonify({'error': f'文件 {file_id} 不存在'}), 404
    
    job_id = conversion_jobs.create_job(file_ids[0])
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        conversion_jobs.update_progress(job_id, 30)
        
        result = audio_merge(file_ids, output_format)
        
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

@app.route('/api/audio/channel', methods=['POST'])
def audio_channel_api():
    data = request.json
    file_id = data.get('file_id')
    channel_mode = data.get('channel_mode', 'center')
    
    if not file_id:
        return jsonify({'error': '缺少文件ID'}), 400
    
    if file_id not in file_storage:
        return jsonify({'error': '文件不存在'}), 404
    
    valid_modes = ['left', 'right', 'center']
    if channel_mode not in valid_modes:
        return jsonify({'error': f'无效的声道模式，支持: {", ".join(valid_modes)}'}), 400
    
    job_id = conversion_jobs.create_job(file_id)
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        file_data = file_storage[file_id]['content']
        filename = file_storage[file_id]['filename']
        
        conversion_jobs.update_progress(job_id, 30)
        
        result = audio_channel_switch(file_data, filename, channel_mode)
        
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

@app.route('/api/audio/to_text', methods=['POST'])
def audio_to_text_api():
    data = request.json
    file_id = data.get('file_id')
    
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
        
        result = audio_to_text(file_data, filename)
        
        conversion_jobs.update_progress(job_id, 70)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'filename': result['filename'],
            'content': result['content'],
            'mime_type': result['mime_type'],
            'transcript': result['transcript']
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

@app.route('/api/audio/extract_from_url', methods=['POST'])
def audio_extract_from_url_api():
    data = request.json
    url = data.get('url', '')
    
    if not url or not url.strip():
        return jsonify({'error': '请提供有效的URL'}), 400
    
    job_id = conversion_jobs.create_job('url_extract')
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        conversion_jobs.update_progress(job_id, 30)
        
        audio_sources = extract_audio_from_url(url)
        
        conversion_jobs.update_progress(job_id, 100)
        
        conversion_jobs.set_status(job_id, 'completed', result={
            'audio_sources': audio_sources,
            'source_url': url
        })
        
        return jsonify({
            'job_id': job_id,
            'status': 'completed',
            'audio_sources': audio_sources
        })
        
    except Exception as e:
        conversion_jobs.set_status(job_id, 'failed', error=str(e))
        return jsonify({
            'job_id': job_id,
            'status': 'failed',
            'error': str(e)
        }), 500

@app.route('/api/audio/download_from_url', methods=['POST'])
def audio_download_from_url_api():
    data = request.json
    audio_url = data.get('audio_url', '')
    
    if not audio_url or not audio_url.strip():
        return jsonify({'error': '请提供有效的音频URL'}), 400
    
    job_id = conversion_jobs.create_job('audio_download')
    conversion_jobs.update_progress(job_id, 10)
    conversion_jobs.set_status(job_id, 'processing')
    
    try:
        conversion_jobs.update_progress(job_id, 30)
        
        result = download_audio_from_url(audio_url)
        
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
