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
        <div class="conversion-group">
          <h4>图片处理</h4>
          <div 
            v-for="mode in imageModes" 
            :key="mode.value"
            class="mode-item"
            :class="{ 'active': selectedMode === mode.value }"
            @click="selectMode(mode.value)"
          >
            <span class="mode-label">{{ mode.label }}</span>
          </div>
        </div>
        <div class="conversion-group">
          <h4>音频处理</h4>
          <div 
            v-for="mode in audioModes" 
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
          <!-- 错误提示 -->
          <div class="error-message" v-if="errorMessage">
            <span class="error-icon">⚠️</span>
            <span class="error-text">{{ errorMessage }}</span>
            <button class="error-close" @click="clearError">×</button>
          </div>

          <!-- 成功提示 -->
          <div class="success-message" v-if="successMessage">
            <span class="success-icon">✓</span>
            <span class="success-text">{{ successMessage }}</span>
            <button class="success-close" @click="clearSuccess">×</button>
          </div>

          <!-- PDF合并模式 - 支持排序 -->
          <div class="pdf-options" v-if="selectedMode === 'pdf_merge'">
            <div class="option-info">
              <p>上传多个PDF文件，按列表顺序合并。拖拽文件可调整顺序。</p>
            </div>
          </div>

          <!-- PDF提取模式 - 页码选择 -->
          <div class="pdf-options" v-if="selectedMode === 'pdf_extract'">
            <div class="option-group">
              <label>
                <input type="radio" v-model="extractMode" value="range" />
                提取指定页码
              </label>
              <label>
                <input type="radio" v-model="extractMode" value="all" />
                提取所有页面（每页单独保存）
              </label>
            </div>
            <div class="page-input-group" v-if="extractMode === 'range'">
              <label>输入页码（用逗号分隔，如：1,3,5-7）：</label>
              <input 
                type="text" 
                v-model="pageNumbers" 
                placeholder="例如：1,3,5-7"
                class="page-input"
              />
              <p class="page-hint" v-if="uploadedFiles[0]?.pageInfo">
                该PDF共 {{ uploadedFiles[0].pageInfo.pageCount }} 页
              </p>
            </div>
          </div>

          <!-- PDF删除页面模式 -->
          <div class="pdf-options" v-if="selectedMode === 'pdf_delete'">
            <div class="page-input-group">
              <label>输入要删除的页码（用逗号分隔，如：1,3,5-7）：</label>
              <input 
                type="text" 
                v-model="deletePageNumbers" 
                placeholder="例如：1,3,5-7"
                class="page-input"
              />
              <p class="page-hint" v-if="uploadedFiles[0]?.pageInfo">
                该PDF共 {{ uploadedFiles[0].pageInfo.pageCount }} 页
              </p>
            </div>
          </div>

          <!-- PDF加密模式 -->
          <div class="pdf-options" v-if="selectedMode === 'pdf_encrypt'">
            <div class="password-input-group">
              <label>设置密码：</label>
              <input 
                type="password" 
                v-model="encryptPassword" 
                placeholder="请输入密码"
                class="password-input"
              />
              <label>确认密码：</label>
              <input 
                type="password" 
                v-model="encryptPasswordConfirm" 
                placeholder="请再次输入密码"
                class="password-input"
              />
              <p class="password-hint error" v-if="encryptPassword && encryptPassword !== encryptPasswordConfirm">
                两次输入的密码不一致
              </p>
            </div>
          </div>

          <!-- PDF解密模式 -->
          <div class="pdf-options" v-if="selectedMode === 'pdf_decrypt'">
            <div class="password-input-group">
              <label>输入密码：</label>
              <input 
                type="password" 
                v-model="decryptPassword" 
                placeholder="请输入PDF密码"
                class="password-input"
              />
              <p class="page-hint" v-if="uploadedFiles[0]?.pageInfo?.isEncrypted">
                该PDF已加密
              </p>
            </div>
          </div>

          <!-- PDF AI总结模式 -->
          <div class="pdf-options ai-config-section" v-if="selectedMode === 'pdf_ai_summarize'">
            <div class="option-info">
              <p>请配置AI服务信息，系统将自动提取PDF内容并发送给AI生成摘要。</p>
            </div>
            <div class="ai-config-form">
              <div class="form-group">
                <label>AI提供商：</label>
                <select v-model="aiConfig.provider" class="form-select">
                  <option value="openai">OpenAI</option>
                  <option value="anthropic">Anthropic (Claude)</option>
                  <option value="azure">Azure OpenAI</option>
                  <option value="custom">自定义</option>
                </select>
              </div>
              <div class="form-group">
                <label>API地址：</label>
                <input 
                  type="text" 
                  v-model="aiConfig.apiUrl" 
                  :placeholder="getApiUrlPlaceholder()"
                  class="form-input"
                />
                <p class="form-hint">留空则使用默认API地址</p>
              </div>
              <div class="form-group">
                <label>API Key：</label>
                <input 
                  type="password" 
                  v-model="aiConfig.apiKey" 
                  placeholder="请输入您的API Key"
                  class="form-input"
                />
                <p class="form-hint error" v-if="!aiConfig.apiKey.trim()">API Key 为必填项</p>
              </div>
              <div class="form-group">
                <label>模型名称：</label>
                <input 
                  type="text" 
                  v-model="aiConfig.model" 
                  :placeholder="getModelPlaceholder()"
                  class="form-input"
                />
                <p class="form-hint">留空则使用默认模型</p>
              </div>
            </div>
          </div>

          <!-- 图片压缩模式 -->
          <div class="pdf-options image-config-section" v-if="selectedMode === 'image_compress'">
            <div class="option-info">
              <p>上传图片文件，设置压缩质量后进行压缩。支持批量处理。</p>
            </div>
            <div class="image-config-form">
              <div class="form-group">
                <label>压缩质量：</label>
                <div class="quality-slider-group">
                  <input 
                    type="range" 
                    v-model.number="imageCompressQuality" 
                    min="10" 
                    max="100" 
                    step="5"
                    class="quality-slider"
                  />
                  <span class="quality-value">{{ imageCompressQuality }}%</span>
                </div>
                <p class="form-hint">质量越低，压缩率越高，图片体积越小</p>
              </div>
            </div>
          </div>

          <!-- 图片拼接模式 -->
          <div class="pdf-options image-config-section" v-if="selectedMode === 'image_stitch'">
            <div class="option-info">
              <p>上传多张图片，选择拼接模式后进行拼接。拼接前会先缩放到统一尺寸。</p>
            </div>
            <div class="image-config-form">
              <div class="form-group">
                <label>拼接模式：</label>
                <div class="stitch-mode-group">
                  <label class="stitch-mode-option">
                    <input type="radio" v-model="imageStitchMode" value="horizontal" />
                    <span>横向拼接</span>
                  </label>
                  <label class="stitch-mode-option">
                    <input type="radio" v-model="imageStitchMode" value="vertical" />
                    <span>纵向拼接</span>
                  </label>
                  <label class="stitch-mode-option">
                    <input type="radio" v-model="imageStitchMode" value="grid" />
                    <span>九宫格</span>
                  </label>
                </div>
              </div>
              <div class="form-group">
                <label>目标尺寸：</label>
                <div class="size-input-group">
                  <div class="size-input-item">
                    <label>宽度：</label>
                    <input 
                      type="number" 
                      v-model.number="imageStitchTargetWidth" 
                      min="100" 
                      max="4000"
                      class="size-input"
                    />
                    <span class="size-unit">px</span>
                  </div>
                  <div class="size-input-item">
                    <label>高度：</label>
                    <input 
                      type="number" 
                      v-model.number="imageStitchTargetHeight" 
                      min="100" 
                      max="4000"
                      class="size-input"
                    />
                    <span class="size-unit">px</span>
                  </div>
                </div>
                <p class="form-hint">所有图片将先缩放到此尺寸后再拼接</p>
              </div>
            </div>
          </div>

          <!-- 图片格式转换模式 -->
          <div class="pdf-options image-config-section" v-if="selectedMode === 'image_convert'">
            <div class="option-info">
              <p>上传图片文件，选择目标格式后进行转换。支持图片转ASCII和ASCII转图片。</p>
            </div>
            <div class="image-config-form">
              <div class="form-group">
                <label>目标格式：</label>
                <select v-model="imageConvertFormat" class="form-select">
                  <option value="png">PNG</option>
                  <option value="jpg">JPG</option>
                  <option value="webp">WebP</option>
                  <option value="ascii">ASCII 艺术（图片转ASCII）</option>
                  <option value="ascii_to_image">ASCII 转图片</option>
                </select>
              </div>
              
              <!-- ASCII 艺术选项 -->
              <div class="form-group" v-if="imageConvertFormat === 'ascii'">
                <label>ASCII 字符宽度：</label>
                <div class="ascii-size-group">
                  <input 
                    type="range" 
                    v-model.number="imageConvertAsciiSize" 
                    min="40" 
                    max="200" 
                    step="10"
                    class="ascii-slider"
                  />
                  <span class="ascii-value">{{ imageConvertAsciiSize }} 字符</span>
                </div>
                <p class="form-hint">字符宽度越大，细节越丰富，但文件也越大</p>
              </div>
              
              <!-- ASCII 转图片选项 -->
              <div class="form-group" v-if="imageConvertFormat === 'ascii_to_image'">
                <label>ASCII 文本：</label>
                <textarea 
                  v-model="asciiToImageText" 
                  placeholder="在此输入ASCII艺术文本..."
                  class="ascii-textarea"
                  rows="10"
                ></textarea>
                <p class="form-hint">输入ASCII艺术文本，将转换为图片</p>
              </div>
              
              <!-- ASCII 转图片样式选项 -->
              <div class="form-group" v-if="imageConvertFormat === 'ascii_to_image'">
                <label>样式设置：</label>
                <div class="style-input-group">
                  <div class="color-input-item">
                    <label>背景色：</label>
                    <input 
                      type="color" 
                      v-model="asciiToImageBgColor"
                      class="color-input"
                    />
                    <span class="color-value">{{ asciiToImageBgColor }}</span>
                  </div>
                  <div class="color-input-item">
                    <label>文字色：</label>
                    <input 
                      type="color" 
                      v-model="asciiToImageTextColor"
                      class="color-input"
                    />
                    <span class="color-value">{{ asciiToImageTextColor }}</span>
                  </div>
                  <div class="font-size-item">
                    <label>字体大小：</label>
                    <input 
                      type="number" 
                      v-model.number="asciiToImageFontSize" 
                      min="8" 
                      max="24"
                      class="font-size-input"
                    />
                    <span class="size-unit">px</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 音频拼接模式 -->
          <div class="pdf-options image-config-section" v-if="selectedMode === 'audio_merge'">
            <div class="option-info">
              <p>上传多个音频文件，按列表顺序拼接。拖拽文件可调整顺序。</p>
            </div>
            <div class="image-config-form">
              <div class="form-group">
                <label>输出格式：</label>
                <select v-model="audioMergeOutputFormat" class="form-select">
                  <option value="mp3">MP3</option>
                  <option value="wav">WAV</option>
                  <option value="ogg">OGG</option>
                </select>
              </div>
            </div>
          </div>

          <!-- 声道切换模式 -->
          <div class="pdf-options image-config-section" v-if="selectedMode === 'audio_channel'">
            <div class="option-info">
              <p>上传音频文件，选择目标声道模式进行转换。</p>
            </div>
            <div class="image-config-form">
              <div class="form-group">
                <label>声道模式：</label>
                <div class="stitch-mode-group">
                  <label class="stitch-mode-option">
                    <input type="radio" v-model="audioChannelMode" value="left" />
                    <span>左声道</span>
                  </label>
                  <label class="stitch-mode-option">
                    <input type="radio" v-model="audioChannelMode" value="right" />
                    <span>右声道</span>
                  </label>
                  <label class="stitch-mode-option">
                    <input type="radio" v-model="audioChannelMode" value="center" />
                    <span>中间声道（双声道）</span>
                  </label>
                </div>
              </div>
            </div>
          </div>

          <!-- 语音转文字模式 -->
          <div class="pdf-options image-config-section" v-if="selectedMode === 'audio_to_text'">
            <div class="option-info">
              <p>上传音频文件，系统将自动识别语音内容并转换为文字。</p>
              <p class="form-hint">支持格式：MP3, WAV, OGG, FLAC, M4A, AAC</p>
            </div>
          </div>

          <!-- 音频提取模式 -->
          <div class="pdf-options image-config-section" v-if="selectedMode === 'audio_extract'">
            <div class="option-info">
              <p>输入网页链接，系统将自动解析页面中的音频资源并列出供下载。</p>
            </div>
            <div class="image-config-form">
              <div class="form-group">
                <label>网页链接：</label>
                <input 
                  type="text" 
                  v-model="audioExtractUrl" 
                  placeholder="请输入网页URL，例如：https://example.com/page"
                  class="form-input"
                  @keyup.enter="startConversion"
                />
                <p class="form-hint">输入包含音频资源的网页地址，按回车或点击按钮开始提取</p>
              </div>
            </div>
            
            <!-- 提取操作按钮 -->
            <div class="action-buttons" style="margin-top: 20px;">
              <button 
                class="convert-btn" 
                :disabled="isConverting || !audioExtractUrl.trim()"
                @click="startConversion"
              >
                <span v-if="!isConverting">开始提取</span>
                <span v-if="isConverting">提取中...</span>
              </button>
              <button 
                class="clear-btn" 
                :disabled="isConverting"
                @click="clearAudioExtract"
              >
                清空
              </button>
            </div>
            
            <!-- 提取到的音频列表 -->
            <div class="extracted-audio-list" v-if="extractedAudioSources.length > 0">
              <h3>提取到的音频资源 ({{ extractedAudioSources.length }})</h3>
              <div class="audio-items">
                <div 
                  v-for="(audio, index) in extractedAudioSources" 
                  :key="index"
                  class="audio-item"
                >
                  <div class="audio-info">
                    <span class="audio-title">{{ audio.title }}</span>
                    <span class="audio-type">{{ audio.type === 'audio_tag' ? '内嵌音频' : audio.type === 'source_tag' ? '音频源' : '链接音频' }}</span>
                  </div>
                  <div class="audio-actions">
                    <button class="download-btn" @click="downloadExtractedAudio(audio.url, audio.title)">
                      下载
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 语音转文字结果展示 -->
          <div class="summary-result" v-if="transcriptResult">
            <h3>语音转文字结果</h3>
            <div class="summary-content">
              <h4>转换结果：</h4>
              <div class="summary-text">
                <pre>{{ transcriptResult }}</pre>
              </div>
            </div>
            <div class="summary-actions">
              <button 
                class="copy-summary-btn" 
                @click="copyTranscript"
              >
                复制文字
              </button>
            </div>
          </div>

          <div class="upload-zone" v-if="imageConvertFormat !== 'ascii_to_image' && selectedMode !== 'audio_extract'" @click="triggerUpload" @dragover.prevent @drop.prevent="handleDrop">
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
                draggable="true"
                @dragstart="handleDragStart(index)"
                @dragover.prevent
                @drop.prevent="handleDropOnItem(index)"
              >
                <div class="file-handle" v-if="selectedMode === 'pdf_merge' && file.status === 'pending'">⋮⋮</div>
                <div class="file-info">
                  <span class="file-name">{{ file.name }}</span>
                  <span class="file-size">{{ formatFileSize(file.size) }}</span>
                  <span class="file-order" v-if="selectedMode === 'pdf_merge'">第 {{ index + 1 }} 个</span>
                  <span class="file-page-info" v-if="file.pageInfo">
                    共 {{ file.pageInfo.pageCount }} 页
                    <span v-if="file.pageInfo.isEncrypted">（已加密）</span>
                  </span>
                </div>
                <div class="file-status">
                  <span v-if="file.status === 'pending'">等待处理</span>
                  <span v-if="file.status === 'processing'" class="processing-text">处理中...</span>
                  <span v-if="file.status === 'success'" class="success-text">✓ 处理成功</span>
                  <span v-if="file.status === 'error'" class="error-text">✗ 处理失败</span>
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
                :disabled="isConverting || uploadedFiles.length === 0 || !canStartConversion"
                @click="startConversion"
              >
                <span v-if="!isConverting">开始处理</span>
                <span v-if="isConverting">处理中...</span>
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

          <!-- AI总结结果展示 -->
          <div class="summary-result" v-if="summaryResult">
            <h3>AI总结结果</h3>
            <div class="summary-info">
              <span class="summary-pages">共 {{ summaryResult.page_count }} 页</span>
            </div>
            <div class="summary-content">
              <h4>摘要：</h4>
              <div class="summary-text">
                <pre>{{ summaryResult.summary }}</pre>
              </div>
            </div>
            <div class="summary-original" v-if="showOriginalText">
              <h4>原文：</h4>
              <div class="original-text">
                <pre>{{ summaryResult.original_text }}</pre>
              </div>
            </div>
            <div class="summary-actions">
              <button 
                class="toggle-original-btn" 
                @click="showOriginalText = !showOriginalText"
              >
                {{ showOriginalText ? '隐藏原文' : '查看原文' }}
              </button>
              <button 
                class="copy-summary-btn" 
                @click="copySummary"
              >
                复制摘要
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
      dragIndex: null,
      extractMode: 'range',
      pageNumbers: '',
      deletePageNumbers: '',
      encryptPassword: '',
      encryptPasswordConfirm: '',
      decryptPassword: '',
      errorMessage: '',
      successMessage: '',
      aiConfig: {
        provider: 'openai',
        apiUrl: '',
        apiKey: '',
        model: ''
      },
      summaryResult: null,
      showOriginalText: false,
      tableModes: [
        { value: 'excel_to_csv', label: 'Excel 转 CSV' },
        { value: 'csv_to_excel', label: 'CSV 转 Excel' },
        { value: 'excel_to_json', label: 'Excel 转 JSON' },
        { value: 'json_to_excel', label: 'JSON 转 Excel' },
        { value: 'csv_to_json', label: 'CSV 转 JSON' },
        { value: 'json_to_csv', label: 'JSON 转 CSV' }
      ],
      pdfModes: [
        { value: 'pdf_to_text', label: 'PDF 提取文字' },
        { value: 'pdf_merge', label: 'PDF 合并' },
        { value: 'pdf_extract', label: 'PDF 提取页面' },
        { value: 'pdf_delete', label: 'PDF 删除页面' },
        { value: 'pdf_encrypt', label: 'PDF 加密' },
        { value: 'pdf_decrypt', label: 'PDF 解密' },
        { value: 'pdf_ai_summarize', label: 'PDF AI总结' }
      ],
      imageModes: [
        { value: 'image_compress', label: '图片压缩' },
        { value: 'image_stitch', label: '图片拼接' },
        { value: 'image_convert', label: '图片格式转换' }
      ],
      audioModes: [
        { value: 'audio_merge', label: '音频拼接' },
        { value: 'audio_channel', label: '声道切换' },
        { value: 'audio_to_text', label: '语音转文字' },
        { value: 'audio_extract', label: '音频提取（从URL）' }
      ],
      imageCompressQuality: 80,
      imageStitchMode: 'horizontal',
      imageStitchTargetWidth: 800,
      imageStitchTargetHeight: 600,
      imageConvertFormat: 'png',
      imageConvertAsciiSize: 80,
      asciiToImageText: '',
      asciiToImageBgColor: '#ffffff',
      asciiToImageTextColor: '#000000',
      asciiToImageFontSize: 12,
      audioMergeOutputFormat: 'mp3',
      audioChannelMode: 'center',
      audioExtractUrl: '',
      extractedAudioSources: [],
      transcriptResult: null
    }
  },
  computed: {
    currentModeLabel() {
      const allModes = [...this.tableModes, ...this.pdfModes, ...this.imageModes, ...this.audioModes]
      const mode = allModes.find(m => m.value === this.selectedMode)
      return mode ? mode.label : ''
    },
    acceptedFileTypes() {
      if (!this.selectedMode) return ''
      
      if (this.selectedMode === 'image_convert') {
        if (this.imageConvertFormat === 'ascii_to_image') {
          return ''
        } else {
          return '.jpg,.jpeg,.png,.gif,.bmp,.webp'
        }
      }
      
      if (this.selectedMode === 'audio_extract') {
        return ''
      }
      
      const typeMap = {
        'excel_to_csv': '.xlsx,.xls',
        'csv_to_excel': '.csv',
        'excel_to_json': '.xlsx,.xls',
        'json_to_excel': '.json',
        'csv_to_json': '.csv',
        'json_to_csv': '.json',
        'pdf_to_text': '.pdf',
        'pdf_merge': '.pdf',
        'pdf_extract': '.pdf',
        'pdf_delete': '.pdf',
        'pdf_encrypt': '.pdf',
        'pdf_decrypt': '.pdf',
        'pdf_ai_summarize': '.pdf',
        'image_compress': '.jpg,.jpeg,.png,.gif,.bmp,.webp',
        'image_stitch': '.jpg,.jpeg,.png,.gif,.bmp,.webp',
        'audio_merge': '.mp3,.wav,.ogg,.flac,.m4a,.aac,.wma',
        'audio_channel': '.mp3,.wav,.ogg,.flac,.m4a,.aac,.wma',
        'audio_to_text': '.mp3,.wav,.ogg,.flac,.m4a,.aac,.wma'
      }
      return typeMap[this.selectedMode] || ''
    },
    acceptedFileTypesDisplay() {
      if (!this.selectedMode) return ''
      
      if (this.selectedMode === 'image_convert') {
        if (this.imageConvertFormat === 'ascii_to_image') {
          return ''
        } else {
          return '图片 (.jpg, .jpeg, .png, .gif, .bmp, .webp)'
        }
      }
      
      if (this.selectedMode === 'audio_extract') {
        return ''
      }
      
      const typeMap = {
        'excel_to_csv': 'Excel (.xlsx, .xls)',
        'csv_to_excel': 'CSV (.csv)',
        'excel_to_json': 'Excel (.xlsx, .xls)',
        'json_to_excel': 'JSON (.json)',
        'csv_to_json': 'CSV (.csv)',
        'json_to_csv': 'JSON (.json)',
        'pdf_to_text': 'PDF (.pdf)',
        'pdf_merge': 'PDF (.pdf)',
        'pdf_extract': 'PDF (.pdf)',
        'pdf_delete': 'PDF (.pdf)',
        'pdf_encrypt': 'PDF (.pdf)',
        'pdf_decrypt': 'PDF (.pdf)',
        'pdf_ai_summarize': 'PDF (.pdf)',
        'image_compress': '图片 (.jpg, .jpeg, .png, .gif, .bmp, .webp)',
        'image_stitch': '图片 (.jpg, .jpeg, .png, .gif, .bmp, .webp)',
        'audio_merge': '音频 (.mp3, .wav, .ogg, .flac, .m4a, .aac)',
        'audio_channel': '音频 (.mp3, .wav, .ogg, .flac, .m4a, .aac)',
        'audio_to_text': '音频 (.mp3, .wav, .ogg, .flac, .m4a, .aac)'
      }
      return typeMap[this.selectedMode] || ''
    },
    canStartConversion() {
      if (this.selectedMode === 'pdf_merge') {
        return this.uploadedFiles.length >= 2
      }
      if (this.selectedMode === 'pdf_extract') {
        if (this.extractMode === 'range') {
          return this.pageNumbers.trim() !== ''
        }
        return true
      }
      if (this.selectedMode === 'pdf_delete') {
        return this.deletePageNumbers.trim() !== ''
      }
      if (this.selectedMode === 'pdf_encrypt') {
        return this.encryptPassword !== '' && this.encryptPassword === this.encryptPasswordConfirm
      }
      if (this.selectedMode === 'pdf_decrypt') {
        return this.decryptPassword !== ''
      }
      if (this.selectedMode === 'pdf_ai_summarize') {
        return this.aiConfig.apiKey.trim() !== ''
      }
      if (this.selectedMode === 'image_stitch') {
        return this.uploadedFiles.length >= 2
      }
      if (this.selectedMode === 'image_convert') {
        if (this.imageConvertFormat === 'ascii_to_image') {
          return this.asciiToImageText.trim() !== ''
        }
        return true
      }
      if (this.selectedMode === 'audio_merge') {
        return this.uploadedFiles.length >= 2
      }
      if (this.selectedMode === 'audio_extract') {
        return this.audioExtractUrl.trim() !== ''
      }
      return true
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
      this.extractMode = 'range'
      this.pageNumbers = ''
      this.deletePageNumbers = ''
      this.encryptPassword = ''
      this.encryptPasswordConfirm = ''
      this.decryptPassword = ''
      this.summaryResult = null
      this.showOriginalText = false
      this.imageCompressQuality = 80
      this.imageStitchMode = 'horizontal'
      this.imageStitchTargetWidth = 800
      this.imageStitchTargetHeight = 600
      this.imageConvertFormat = 'png'
      this.imageConvertAsciiSize = 80
      this.asciiToImageText = ''
      this.asciiToImageBgColor = '#ffffff'
      this.asciiToImageTextColor = '#000000'
      this.asciiToImageFontSize = 12
      this.audioMergeOutputFormat = 'mp3'
      this.audioChannelMode = 'center'
      this.audioExtractUrl = ''
      this.extractedAudioSources = []
      this.transcriptResult = null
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
    handleDragStart(index) {
      this.dragIndex = index
    },
    handleDropOnItem(targetIndex) {
      if (this.dragIndex !== null && this.dragIndex !== targetIndex) {
        const file = this.uploadedFiles.splice(this.dragIndex, 1)[0]
        this.uploadedFiles.splice(targetIndex, 0, file)
      }
      this.dragIndex = null
    },
    async addFiles(files) {
      for (let file of files) {
        if (this.validateFile(file)) {
          const fileItem = {
            file: file,
            name: file.name,
            size: file.size,
            status: 'pending',
            fileId: null,
            jobId: null,
            pageInfo: null
          }
          this.uploadedFiles.push(fileItem)
          
          if (this.selectedMode?.startsWith('pdf_')) {
            await this.loadPdfInfo(fileItem)
          }
        }
      }
    },
    async loadPdfInfo(fileItem) {
      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        const tempFileId = uploadResponse.data.file_id
        
        const infoResponse = await axios.get(`/api/pdf/info/${tempFileId}`)
        
        fileItem.pageInfo = {
          pageCount: infoResponse.data.page_count,
          isEncrypted: infoResponse.data.is_encrypted
        }
        
        await axios.delete(`/api/cleanup/${tempFileId}`)
        
      } catch (error) {
        console.error('获取PDF信息失败:', error)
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
    parsePageNumbers(input) {
      const pages = new Set()
      const parts = input.split(',')
      
      for (let part of parts) {
        part = part.trim()
        if (part.includes('-')) {
          const [start, end] = part.split('-').map(n => parseInt(n.trim()))
          if (!isNaN(start) && !isNaN(end) && start <= end) {
            for (let i = start; i <= end; i++) {
              pages.add(i)
            }
          }
        } else {
          const num = parseInt(part)
          if (!isNaN(num)) {
            pages.add(num)
          }
        }
      }
      
      return Array.from(pages).sort((a, b) => a - b)
    },
    validatePageNumbers(pages, maxPage) {
      const invalidPages = pages.filter(p => p < 1 || p > maxPage)
      return {
        valid: invalidPages.length === 0,
        invalidPages: invalidPages
      }
    },
    showError(message) {
      this.errorMessage = message
      this.successMessage = ''
    },
    showSuccess(message) {
      this.successMessage = message
      this.errorMessage = ''
    },
    clearError() {
      this.errorMessage = ''
    },
    clearSuccess() {
      this.successMessage = ''
    },
    async startConversion() {
      if (this.selectedMode === 'audio_extract') {
        if (!this.audioExtractUrl.trim() || this.isConverting) return
        
        this.clearError()
        this.clearSuccess()
        this.isConverting = true
        this.totalProgress = 0
        
        try {
          await this.handleAudioExtract()
          this.showSuccess('音频提取完成')
        } catch (error) {
          console.error('Audio extract error:', error)
          let errorMsg = '处理失败'
          
          if (error.response) {
            if (error.response.data && error.response.data.error) {
              errorMsg = error.response.data.error
            } else if (error.response.status === 400) {
              errorMsg = '请求参数错误，请检查输入'
            } else if (error.response.status === 404) {
              errorMsg = '资源不存在'
            } else if (error.response.status === 500) {
              errorMsg = '服务器内部错误'
            } else {
              errorMsg = `请求失败: ${error.response.status}`
            }
          } else if (error.message) {
            errorMsg = `处理失败: ${error.message}`
          }
          
          this.showError(errorMsg)
        }
        
        this.isConverting = false
        return
      }
      
      if (this.uploadedFiles.length === 0 || this.isConverting) return
      
      this.clearError()
      this.clearSuccess()

      if (this.selectedMode === 'pdf_extract' && this.extractMode === 'range') {
        const fileItem = this.uploadedFiles[0]
        if (fileItem.pageInfo) {
          const pages = this.parsePageNumbers(this.pageNumbers)
          const validation = this.validatePageNumbers(pages, fileItem.pageInfo.pageCount)
          if (!validation.valid) {
            this.showError(`页码 ${validation.invalidPages.join(', ')} 超出范围，该PDF共 ${fileItem.pageInfo.pageCount} 页`)
            return
          }
        }
      }

      if (this.selectedMode === 'pdf_delete') {
        const fileItem = this.uploadedFiles[0]
        if (fileItem.pageInfo) {
          const pages = this.parsePageNumbers(this.deletePageNumbers)
          const validation = this.validatePageNumbers(pages, fileItem.pageInfo.pageCount)
          if (!validation.valid) {
            this.showError(`页码 ${validation.invalidPages.join(', ')} 超出范围，该PDF共 ${fileItem.pageInfo.pageCount} 页`)
            return
          }
        }
      }

      this.isConverting = true
      this.totalProgress = 0

      try {
        if (this.selectedMode === 'pdf_merge') {
          await this.handlePdfMerge()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'pdf_extract') {
          await this.handlePdfExtract()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'pdf_delete') {
          await this.handlePdfDelete()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'pdf_encrypt') {
          await this.handlePdfEncrypt()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'pdf_decrypt') {
          await this.handlePdfDecrypt()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'pdf_ai_summarize') {
          await this.handlePdfAiSummarize()
          this.showSuccess('AI总结完成')
        } else if (this.selectedMode === 'image_compress') {
          await this.handleImageCompress()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'image_stitch') {
          await this.handleImageStitch()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'image_convert') {
          await this.handleImageConvert()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'audio_merge') {
          await this.handleAudioMerge()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'audio_channel') {
          await this.handleAudioChannel()
          this.showSuccess('处理完成，文件已自动下载')
        } else if (this.selectedMode === 'audio_to_text') {
          await this.handleAudioToText()
          this.showSuccess('语音转文字完成')
        } else {
          await this.handleStandardConversion()
          this.showSuccess('处理完成，文件已自动下载')
        }
      } catch (error) {
        console.error('Conversion error:', error)
        let errorMsg = '处理失败'
        
        if (error.response) {
          if (error.response.data && error.response.data.error) {
            errorMsg = error.response.data.error
          } else if (error.response.status === 400) {
            errorMsg = '请求参数错误，请检查输入'
          } else if (error.response.status === 404) {
            errorMsg = '资源不存在'
          } else if (error.response.status === 500) {
            errorMsg = '服务器内部错误'
          } else {
            errorMsg = `请求失败: ${error.response.status}`
          }
        } else if (error.message) {
          if (error.message.includes('密码错误') || error.message.includes('password')) {
            errorMsg = '密码错误，请检查密码是否正确'
          } else if (error.message.includes('范围') || error.message.includes('page')) {
            errorMsg = error.message
          } else {
            errorMsg = `处理失败: ${error.message}`
          }
        }
        
        this.showError(errorMsg)
      }

      this.isConverting = false
    },
    async handlePdfMerge() {
      const fileIds = []
      
      for (let i = 0; i < this.uploadedFiles.length; i++) {
        const fileItem = this.uploadedFiles[i]
        fileItem.status = 'processing'
        
        try {
          const uploadResponse = await this.uploadFile(fileItem.file)
          fileItem.fileId = uploadResponse.data.file_id
          fileIds.push(fileItem.fileId)
          
          this.totalProgress = Math.round(((i + 1) / (this.uploadedFiles.length + 1)) * 100)
        } catch (error) {
          fileItem.status = 'error'
          throw error
        }
      }

      this.totalProgress = 80

      try {
        const mergeResponse = await axios.post('/api/pdf/merge', {
          file_ids: fileIds
        })
        
        const jobId = mergeResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        for (let fileItem of this.uploadedFiles) {
          fileItem.status = 'success'
        }
        
        this.totalProgress = 100
      } catch (error) {
        for (let fileItem of this.uploadedFiles) {
          if (fileItem.status === 'processing') {
            fileItem.status = 'error'
          }
        }
        throw error
      }
    },
    async handlePdfExtract() {
      const fileItem = this.uploadedFiles[0]
      fileItem.status = 'processing'

      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        fileItem.fileId = uploadResponse.data.file_id
        this.totalProgress = 30

        const pages = this.extractMode === 'range' ? this.parsePageNumbers(this.pageNumbers) : []
        const extractAll = this.extractMode === 'all'

        const extractResponse = await axios.post('/api/pdf/extract', {
          file_id: fileItem.fileId,
          pages: pages,
          extract_all: extractAll
        })

        this.totalProgress = 70
        const jobId = extractResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        fileItem.status = 'success'
        this.totalProgress = 100
      } catch (error) {
        fileItem.status = 'error'
        throw error
      }
    },
    async handlePdfDelete() {
      const fileItem = this.uploadedFiles[0]
      fileItem.status = 'processing'

      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        fileItem.fileId = uploadResponse.data.file_id
        this.totalProgress = 30

        const pages = this.parsePageNumbers(this.deletePageNumbers)

        const deleteResponse = await axios.post('/api/pdf/delete', {
          file_id: fileItem.fileId,
          pages: pages
        })

        this.totalProgress = 70
        const jobId = deleteResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        fileItem.status = 'success'
        this.totalProgress = 100
      } catch (error) {
        fileItem.status = 'error'
        throw error
      }
    },
    async handlePdfEncrypt() {
      const fileItem = this.uploadedFiles[0]
      fileItem.status = 'processing'

      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        fileItem.fileId = uploadResponse.data.file_id
        this.totalProgress = 30

        const encryptResponse = await axios.post('/api/pdf/encrypt', {
          file_id: fileItem.fileId,
          password: this.encryptPassword
        })

        this.totalProgress = 70
        const jobId = encryptResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        fileItem.status = 'success'
        this.totalProgress = 100
      } catch (error) {
        fileItem.status = 'error'
        throw error
      }
    },
    async handlePdfDecrypt() {
      const fileItem = this.uploadedFiles[0]
      fileItem.status = 'processing'

      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        fileItem.fileId = uploadResponse.data.file_id
        this.totalProgress = 30

        const decryptResponse = await axios.post('/api/pdf/decrypt', {
          file_id: fileItem.fileId,
          password: this.decryptPassword
        })

        this.totalProgress = 70
        const jobId = decryptResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        fileItem.status = 'success'
        this.totalProgress = 100
      } catch (error) {
        fileItem.status = 'error'
        throw error
      }
    },
    async handlePdfAiSummarize() {
      const fileItem = this.uploadedFiles[0]
      fileItem.status = 'processing'

      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        fileItem.fileId = uploadResponse.data.file_id
        this.totalProgress = 30

        const summarizeResponse = await axios.post('/api/pdf/ai_summarize', {
          file_id: fileItem.fileId,
          ai_config: this.aiConfig
        })

        this.totalProgress = 70
        const jobId = summarizeResponse.data.job_id
        const result = await this.waitForCompletionWithResult(jobId)
        
        this.summaryResult = result
        
        fileItem.status = 'success'
        this.totalProgress = 100
      } catch (error) {
        fileItem.status = 'error'
        throw error
      }
    },
    async handleImageCompress() {
      for (let i = 0; i < this.uploadedFiles.length; i++) {
        const fileItem = this.uploadedFiles[i]
        if (fileItem.status !== 'pending') continue

        try {
          fileItem.status = 'processing'
          
          const uploadResponse = await this.uploadFile(fileItem.file)
          fileItem.fileId = uploadResponse.data.file_id

          this.totalProgress = Math.round(((i + 0.5) / this.uploadedFiles.length) * 100)

          const compressResponse = await axios.post('/api/image/compress', {
            file_id: fileItem.fileId,
            quality: this.imageCompressQuality
          })
          fileItem.jobId = compressResponse.data.job_id

          await this.waitForCompletion(fileItem.jobId)

          await this.downloadFile(fileItem.jobId)
          fileItem.status = 'success'

        } catch (error) {
          fileItem.status = 'error'
          console.error('Image compression error:', error)
          throw error
        }

        this.totalProgress = Math.round(((i + 1) / this.uploadedFiles.length) * 100)
      }
    },
    async handleImageStitch() {
      const fileIds = []
      
      for (let i = 0; i < this.uploadedFiles.length; i++) {
        const fileItem = this.uploadedFiles[i]
        fileItem.status = 'processing'
        
        try {
          const uploadResponse = await this.uploadFile(fileItem.file)
          fileItem.fileId = uploadResponse.data.file_id
          fileIds.push(fileItem.fileId)
          
          this.totalProgress = Math.round(((i + 1) / (this.uploadedFiles.length + 1)) * 100)
        } catch (error) {
          fileItem.status = 'error'
          throw error
        }
      }

      this.totalProgress = 80

      try {
        const stitchResponse = await axios.post('/api/image/stitch', {
          file_ids: fileIds,
          stitch_mode: this.imageStitchMode,
          target_width: this.imageStitchTargetWidth,
          target_height: this.imageStitchTargetHeight
        })
        
        const jobId = stitchResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        for (let fileItem of this.uploadedFiles) {
          fileItem.status = 'success'
        }
        
        this.totalProgress = 100
      } catch (error) {
        for (let fileItem of this.uploadedFiles) {
          if (fileItem.status === 'processing') {
            fileItem.status = 'error'
          }
        }
        throw error
      }
    },
    async handleImageConvert() {
      if (this.imageConvertFormat === 'ascii_to_image') {
        try {
          this.totalProgress = 30
          
          const convertResponse = await axios.post('/api/image/ascii_to_image', {
            ascii_text: this.asciiToImageText,
            bg_color: this.asciiToImageBgColor,
            text_color: this.asciiToImageTextColor,
            font_size: this.asciiToImageFontSize
          })
          
          this.totalProgress = 70
          const jobId = convertResponse.data.job_id
          await this.waitForCompletion(jobId)
          await this.downloadFile(jobId)
          
          this.totalProgress = 100
        } catch (error) {
          throw error
        }
      } else {
        for (let i = 0; i < this.uploadedFiles.length; i++) {
          const fileItem = this.uploadedFiles[i]
          if (fileItem.status !== 'pending') continue

          try {
            fileItem.status = 'processing'
            
            const uploadResponse = await this.uploadFile(fileItem.file)
            fileItem.fileId = uploadResponse.data.file_id

            this.totalProgress = Math.round(((i + 0.5) / this.uploadedFiles.length) * 100)

            let convertResponse
            if (this.imageConvertFormat === 'ascii') {
              convertResponse = await axios.post('/api/image/to_ascii', {
                file_id: fileItem.fileId,
                output_width: this.imageConvertAsciiSize
              })
            } else {
              convertResponse = await axios.post('/api/image/convert', {
                file_id: fileItem.fileId,
                output_format: this.imageConvertFormat
              })
            }
            fileItem.jobId = convertResponse.data.job_id

            await this.waitForCompletion(fileItem.jobId)

            await this.downloadFile(fileItem.jobId)
            fileItem.status = 'success'

          } catch (error) {
            fileItem.status = 'error'
            console.error('Image conversion error:', error)
            throw error
          }

          this.totalProgress = Math.round(((i + 1) / this.uploadedFiles.length) * 100)
        }
      }
    },
    async waitForCompletionWithResult(jobId) {
      return new Promise((resolve, reject) => {
        const checkStatus = async () => {
          try {
            const response = await axios.get(`/api/job/${jobId}`)
            const data = response.data
            
            if (data.status === 'completed') {
              resolve(data.result)
            } else if (data.status === 'failed') {
              reject(new Error(data.error || '处理失败'))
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
    async handleStandardConversion() {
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

          await this.waitForCompletion(fileItem.jobId)

          await this.downloadFile(fileItem.jobId)
          fileItem.status = 'success'

        } catch (error) {
          fileItem.status = 'error'
          console.error('Conversion error:', error)
        }

        this.totalProgress = Math.round(((i + 1) / this.uploadedFiles.length) * 100)
      }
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
    async waitForCompletion(jobId) {
      return new Promise((resolve, reject) => {
        const checkStatus = async () => {
          try {
            const response = await axios.get(`/api/job/${jobId}`)
            const data = response.data
            
            if (data.status === 'completed') {
              resolve()
            } else if (data.status === 'failed') {
              reject(new Error(data.error || '处理失败'))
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
      this.errorMessage = ''
      this.successMessage = ''
    },
    getApiUrlPlaceholder() {
      const placeholders = {
        'openai': 'https://api.openai.com/v1/chat/completions',
        'anthropic': 'https://api.anthropic.com/v1/messages',
        'azure': 'https://{resource}.openai.azure.com/openai/deployments/{deployment}/chat/completions?api-version=2024-02-15-preview',
        'custom': '例如：https://api.example.com/v1/chat/completions'
      }
      return placeholders[this.aiConfig.provider] || ''
    },
    getModelPlaceholder() {
      const placeholders = {
        'openai': 'gpt-3.5-turbo',
        'anthropic': 'claude-3-opus-20240229',
        'azure': '（部署名称已在URL中指定）',
        'custom': '例如：gpt-4'
      }
      return placeholders[this.aiConfig.provider] || ''
    },
    async copySummary() {
      if (!this.summaryResult) return
      
      try {
        await navigator.clipboard.writeText(this.summaryResult.summary)
        this.showSuccess('摘要已复制到剪贴板')
      } catch (error) {
        const textarea = document.createElement('textarea')
        textarea.value = this.summaryResult.summary
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
        this.showSuccess('摘要已复制到剪贴板')
      }
    },
    async copyTranscript() {
      if (!this.transcriptResult) return
      
      try {
        await navigator.clipboard.writeText(this.transcriptResult)
        this.showSuccess('文字已复制到剪贴板')
      } catch (error) {
        const textarea = document.createElement('textarea')
        textarea.value = this.transcriptResult
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        document.body.removeChild(textarea)
        this.showSuccess('文字已复制到剪贴板')
      }
    },
    clearAudioExtract() {
      this.audioExtractUrl = ''
      this.extractedAudioSources = []
      this.clearError()
      this.clearSuccess()
    },
    async handleAudioMerge() {
      const fileIds = []
      
      for (let i = 0; i < this.uploadedFiles.length; i++) {
        const fileItem = this.uploadedFiles[i]
        fileItem.status = 'processing'
        
        try {
          const uploadResponse = await this.uploadFile(fileItem.file)
          fileItem.fileId = uploadResponse.data.file_id
          fileIds.push(fileItem.fileId)
          
          this.totalProgress = Math.round(((i + 1) / (this.uploadedFiles.length + 1)) * 100)
        } catch (error) {
          fileItem.status = 'error'
          throw error
        }
      }

      this.totalProgress = 80

      try {
        const mergeResponse = await axios.post('/api/audio/merge', {
          file_ids: fileIds,
          output_format: this.audioMergeOutputFormat
        })
        
        const jobId = mergeResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        for (let fileItem of this.uploadedFiles) {
          fileItem.status = 'success'
        }
        
        this.totalProgress = 100
      } catch (error) {
        for (let fileItem of this.uploadedFiles) {
          if (fileItem.status === 'processing') {
            fileItem.status = 'error'
          }
        }
        throw error
      }
    },
    async handleAudioChannel() {
      const fileItem = this.uploadedFiles[0]
      fileItem.status = 'processing'

      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        fileItem.fileId = uploadResponse.data.file_id
        this.totalProgress = 30

        const channelResponse = await axios.post('/api/audio/channel', {
          file_id: fileItem.fileId,
          channel_mode: this.audioChannelMode
        })

        this.totalProgress = 70
        const jobId = channelResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        fileItem.status = 'success'
        this.totalProgress = 100
      } catch (error) {
        fileItem.status = 'error'
        throw error
      }
    },
    async handleAudioToText() {
      const fileItem = this.uploadedFiles[0]
      fileItem.status = 'processing'

      try {
        const uploadResponse = await this.uploadFile(fileItem.file)
        fileItem.fileId = uploadResponse.data.file_id
        this.totalProgress = 30

        const textResponse = await axios.post('/api/audio/to_text', {
          file_id: fileItem.fileId
        })

        this.totalProgress = 70
        const jobId = textResponse.data.job_id
        const result = await this.waitForCompletionWithResult(jobId)
        
        this.transcriptResult = result.transcript
        
        fileItem.status = 'success'
        this.totalProgress = 100
      } catch (error) {
        fileItem.status = 'error'
        throw error
      }
    },
    async handleAudioExtract() {
      this.totalProgress = 10
      
      try {
        const extractResponse = await axios.post('/api/audio/extract_from_url', {
          url: this.audioExtractUrl
        })
        
        this.totalProgress = 100
        
        const jobId = extractResponse.data.job_id
        const result = await this.waitForCompletionWithResult(jobId)
        
        this.extractedAudioSources = result.audio_sources || []
        
      } catch (error) {
        throw error
      }
    },
    async downloadExtractedAudio(audioUrl, title) {
      try {
        this.isConverting = true
        this.totalProgress = 10
        
        const downloadResponse = await axios.post('/api/audio/download_from_url', {
          audio_url: audioUrl
        })
        
        this.totalProgress = 70
        const jobId = downloadResponse.data.job_id
        await this.waitForCompletion(jobId)
        await this.downloadFile(jobId)
        
        this.showSuccess('音频下载完成')
        this.totalProgress = 100
      } catch (error) {
        console.error('Download extracted audio error:', error)
        let errorMsg = '下载失败'
        
        if (error.response) {
          if (error.response.data && error.response.data.error) {
            errorMsg = error.response.data.error
          } else if (error.response.status === 400) {
            errorMsg = '请求参数错误'
          } else if (error.response.status === 404) {
            errorMsg = '资源不存在'
          } else if (error.response.status === 500) {
            errorMsg = '服务器内部错误'
          } else {
            errorMsg = `请求失败: ${error.response.status}`
          }
        } else if (error.message) {
          errorMsg = `下载失败: ${error.message}`
        }
        
        this.showError(errorMsg)
      } finally {
        this.isConverting = false
      }
    }
  }
}
</script>
