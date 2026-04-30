<template>
  <div class="home-container">
    <div class="sidebar" :class="{ 'open': isSidebarOpen }">
      <div class="sidebar-header">
        <h3>转换模式</h3>
        <button class="close-btn" @click="toggleSidebar">×</button>
      </div>
      <div class="sidebar-content">
        <div class="conversion-group">
          <h4>表格转换</h4>
          <div 
            v-for="mode in tableModes" 
            :key="mode.value"
            class="mode-item"
            :class="{ 'active': selectedMode === mode.value }"
            @click="selectMode(mode.value)"
          >
            <span class="mode-label">{{ mode.label }}</span>
          </div>
        </div>
        <div class="conversion-group">
          <h4>PDF工具</h4>
          <div 
            v-for="mode in pdfModes" 
            :key="mode.value"
            class="mode-item"
            :class="{ 'active': selectedMode === mode.value }"
            @click="selectMode(mode.value)"
          >
            <span class="mode-label">{{ mode.label }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="main-content" :class="{ 'sidebar-open': isSidebarOpen }">
      <header class="header">
        <button class="menu-btn" @click="toggleSidebar">
          <span></span>
          <span></span>
          <span></span>
        </button>
        <h1>在线文件格式转换工具</h1>
      </header>

      <div class="content-area">
        <div class="mode-display" v-if="selectedMode">
          <div class="current-mode">
            <span class="mode-name">{{ currentModeLabel }}</span>
            <button class="change-btn" @click="toggleSidebar">切换模式</button>
          </div>
        </div>

        <div class="upload-section" v-if="selectedMode">
          <div class="upload-zone" @click="triggerUpload" @dragover.prevent @drop.prevent="handleDrop">
            <input 
              type="file" 
              ref="fileInput"
              :accept="acceptedFileTypes"
              multiple
              @change="handleFileSelect"
              hidden
            />
            <div class="upload-icon">📁</div>
            <p class="upload-text">点击或拖拽文件到此处上传</p>
            <p class="upload-hint">支持批量上传，文件格式: {{ acceptedFileTypesDisplay }}</p>
          </div>

          <div class="file-list" v-if="uploadedFiles.length > 0">
            <h3>已上传文件 ({{ uploadedFiles.length }})</h3>
            <div class="file-items">
              <div 
                v-for="(file, index) in uploadedFiles" 
                :key="index"
                class="file-item"
                :class="{ 'processing': file.status === 'processing', 'success': file.status === 'success', 'error': file.status === 'error' }"
              >
                <div class="file-info">
                  <span class="file-name">{{ file.name }}</span>
                  <span class="file-size">{{ formatFileSize(file.size) }}</span>
                </div>
                <div class="file-status">
                  <span v-if="file.status === 'pending'">等待转换</span>
                  <span v-if="file.status === 'processing'" class="processing-text">转换中...</span>
                  <span v-if="file.status === 'success'" class="success-text">✓ 转换成功</span>
                  <span v-if="file.status === 'error'" class="error-text">✗ 转换失败</span>
                </div>
                <button class="remove-btn" v-if="file.status === 'pending'" @click="removeFile(index)">×</button>
              </div>
            </div>

            <div class="progress-container" v-if="isConverting">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: totalProgress + '%' }"></div>
              </div>
              <span class="progress-text">{{ totalProgress }}%</span>
            </div>

            <div class="action-buttons">
              <button 
                class="convert-btn" 
                :disabled="isConverting || uploadedFiles.length === 0"
                @click="startConversion"
              >
                <span v-if="!isConverting">开始转换</span>
                <span v-if="isConverting">转换中...</span>
              </button>
              <button 
                class="clear-btn" 
                :disabled="isConverting"
                @click="clearAll"
              >
                清空
              </button>
            </div>
          </div>
        </div>

        <div class="no-mode-selected" v-else>
          <div class="empty-icon">🔄</div>
          <h2>请选择转换模式</h2>
          <p>点击左上角菜单按钮选择转换模式</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'Home',
  data() {
    return {
      isSidebarOpen: false,
      selectedMode: null,
      uploadedFiles: [],
      isConverting: false,
      totalProgress: 0,
      tableModes: [
        { value: 'excel_to_csv', label: 'Excel 转 CSV' },
        { value: 'csv_to_excel', label: 'CSV 转 Excel' },
        { value: 'excel_to_json', label: 'Excel 转 JSON' },
        { value: 'json_to_excel', label: 'JSON 转 Excel' },
        { value: 'csv_to_json', label: 'CSV 转 JSON' },
        { value: 'json_to_csv', label: 'JSON 转 CSV' }
      ],
      pdfModes: [
        { value: 'pdf_to_text', label: 'PDF 提取文字' }
      ]
    }
  },
  computed: {
    currentModeLabel() {
      const allModes = [...this.tableModes, ...this.pdfModes]
      const mode = allModes.find(m => m.value === this.selectedMode)
      return mode ? mode.label : ''
    },
    acceptedFileTypes() {
      if (!this.selectedMode) return ''
      const typeMap = {
        'excel_to_csv': '.xlsx,.xls',
        'csv_to_excel': '.csv',
        'excel_to_json': '.xlsx,.xls',
        'json_to_excel': '.json',
        'csv_to_json': '.csv',
        'json_to_csv': '.json',
        'pdf_to_text': '.pdf'
      }
      return typeMap[this.selectedMode] || ''
    },
    acceptedFileTypesDisplay() {
      if (!this.selectedMode) return ''
      const typeMap = {
        'excel_to_csv': 'Excel (.xlsx, .xls)',
        'csv_to_excel': 'CSV (.csv)',
        'excel_to_json': 'Excel (.xlsx, .xls)',
        'json_to_excel': 'JSON (.json)',
        'csv_to_json': 'CSV (.csv)',
        'json_to_csv': 'JSON (.json)',
        'pdf_to_text': 'PDF (.pdf)'
      }
      return typeMap[this.selectedMode] || ''
    }
  },
  methods: {
    toggleSidebar() {
      this.isSidebarOpen = !this.isSidebarOpen
    },
    selectMode(mode) {
      this.selectedMode = mode
      this.isSidebarOpen = false
      this.clearAll()
    },
    triggerUpload() {
      this.$refs.fileInput.click()
    },
    handleFileSelect(event) {
      const files = event.target.files
      this.addFiles(files)
      event.target.value = ''
    },
    handleDrop(event) {
      const files = event.dataTransfer.files
      this.addFiles(files)
    },
    addFiles(files) {
      for (let file of files) {
        if (this.validateFile(file)) {
          this.uploadedFiles.push({
            file: file,
            name: file.name,
            size: file.size,
            status: 'pending',
            fileId: null,
            jobId: null
          })
        }
      }
    },
    validateFile(file) {
      const validExtensions = this.acceptedFileTypes.split(',')
      const fileExtension = '.' + file.name.split('.').pop().toLowerCase()
      return validExtensions.some(ext => ext.toLowerCase() === fileExtension)
    },
    removeFile(index) {
      this.uploadedFiles.splice(index, 1)
    },
    formatFileSize(bytes) {
      if (bytes === 0) return '0 Bytes'
      const k = 1024
      const sizes = ['Bytes', 'KB', 'MB', 'GB']
      const i = Math.floor(Math.log(bytes) / Math.log(k))
      return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
    },
    async startConversion() {
      if (this.uploadedFiles.length === 0 || this.isConverting) return

      this.isConverting = true
      this.totalProgress = 0

      for (let i = 0; i < this.uploadedFiles.length; i++) {
        const fileItem = this.uploadedFiles[i]
        if (fileItem.status !== 'pending') continue

        try {
          fileItem.status = 'processing'
          
          const uploadResponse = await this.uploadFile(fileItem.file)
          fileItem.fileId = uploadResponse.data.file_id

          this.totalProgress = Math.round(((i + 0.5) / this.uploadedFiles.length) * 100)

          const convertResponse = await this.convertFile(fileItem.fileId)
          fileItem.jobId = convertResponse.data.job_id

          await this.waitForCompletion(fileItem.jobId, fileItem)

          await this.downloadFile(fileItem.jobId)
          fileItem.status = 'success'

        } catch (error) {
          fileItem.status = 'error'
          console.error('Conversion error:', error)
        }

        this.totalProgress = Math.round(((i + 1) / this.uploadedFiles.length) * 100)
      }

      this.isConverting = false
    },
    async uploadFile(file) {
      const formData = new FormData()
      formData.append('file', file)
      
      return axios.post('/api/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      })
    },
    async convertFile(fileId) {
      return axios.post('/api/convert', {
        file_id: fileId,
        conversion_type: this.selectedMode
      })
    },
    async waitForCompletion(jobId, fileItem) {
      return new Promise((resolve, reject) => {
        const checkStatus = async () => {
          try {
            const response = await axios.get(`/api/job/${jobId}`)
            const data = response.data
            
            if (data.status === 'completed') {
              resolve()
            } else if (data.status === 'failed') {
              reject(new Error(data.error || 'Conversion failed'))
            } else {
              setTimeout(checkStatus, 500)
            }
          } catch (error) {
            reject(error)
          }
        }
        
        setTimeout(checkStatus, 1000)
      })
    },
    async downloadFile(jobId) {
      try {
        const response = await axios.get(`/api/download/${jobId}`, {
          responseType: 'blob'
        })
        
        const contentDisposition = response.headers['content-disposition']
        let filename = 'converted_file'
        if (contentDisposition) {
          const utf8Match = contentDisposition.match(/filename\*=UTF-8''(.+)/i)
          if (utf8Match && utf8Match[1]) {
            filename = decodeURIComponent(utf8Match[1])
          } else {
            const matches = contentDisposition.match(/filename="?([^"]+)"?/)
            if (matches && matches[1]) {
              filename = matches[1]
            }
          }
        }
        
        const url = window.URL.createObjectURL(new Blob([response.data]))
        const link = document.createElement('a')
        link.href = url
        link.setAttribute('download', filename)
        document.body.appendChild(link)
        link.click()
        document.body.removeChild(link)
        window.URL.revokeObjectURL(url)
        
      } catch (error) {
        console.error('Download error:', error)
        throw error
      }
    },
    clearAll() {
      this.uploadedFiles = []
      this.totalProgress = 0
      this.isConverting = false
    }
  }
}
</script>
