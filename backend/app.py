from flask import Flask, request, jsonify, send_file, make_response
from flask_cors import CORS
import pandas as pd
import io
import uuid
import json
import urllib.parse
from PyPDF2 import PdfReader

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
    
    return jsonify({
        'job_id': job_id,
        'status': job['status'],
        'progress': job['progress'],
        'error': job['error']
    })

@app.route('/api/download/<job_id>', methods=['GET'])
def download_file(job_id):
    job = conversion_jobs.get_job(job_id)
    if not job or job['status'] != 'completed' or not job['result']:
        return jsonify({'error': 'Result not available'}), 404
    
    result = job['result']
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

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
