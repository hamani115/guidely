<template>
  <main class="admin-page">
    <section class="hero">
      <h2>Documents Administration</h2>
    </section>

    <p v-if="message" class="success-message">
      {{ message }}
    </p>

    <p v-if="error" class="error-message">
      {{ error }}
    </p>

    <section class="admin-card">
      <div class="section-heading">
        <div>
          <h3>Documents</h3>

          <p>Documents currently available to Guidely</p>
        </div>

        <span class="document-count">
          {{ documents.length }}
          documents
        </span>
      </div>

      <p v-if="loadingDocuments">Loading documents...</p>

      <div v-else class="document-list">
        <div v-for="document in documents" :key="document.filename" class="document-item">
          <div class="document-info">
            <strong>
              {{ document.filename }}
            </strong>

            <span>
              {{ formatFileSize(document.size_bytes) }}
            </span>
          </div>

          <button
            type="button"
            class="delete-button"
            :disabled="deletingFilename === document.filename"
            @click="deleteDocument(document.filename)"
          >
            {{ deletingFilename === document.filename ? 'Deleting...' : 'Delete' }}
          </button>
        </div>
      </div>
    </section>

    <section class="admin-card">
      <h3>Upload Document</h3>

      <p class="section-description">
        Add a new PDF, TXT, or DOCX document to Guidely (Re-index the documents before searching the
        new uploaded content)
      </p>

      <div class="upload-controls">
        <input
          ref="fileInput"
          type="file"
          accept=".pdf,.txt,.docx,application/pdf,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          :disabled="uploading"
          @change="handleFileChange"
        />

        <button type="button" :disabled="uploading || !selectedFile" @click="uploadDocument">
          {{ uploading ? 'Uploading...' : 'Upload Document' }}
        </button>
      </div>
    </section>

    <section class="admin-card">
      <div class="section-heading">
        <div>
          <h3>Search Index</h3>

          <p>Rebuild the FAISS index using the current documents</p>
        </div>

        <span v-if="reindexRequired" class="warning-badge"> Re-index required </span>
      </div>

      <button type="button" :disabled="reindexing" @click="reindexDocuments">
        {{ reindexing ? 'Re-indexing...' : 'Re-index Documents' }}
      </button>

      <div v-if="reindexResult" class="index-result">
        <h4>Index Result</h4>

        <dl>
          <div>
            <dt>Documents</dt>

            <dd>
              {{ reindexResult.documents_processed }}
            </dd>
          </div>

          <div>
            <dt>Chunks</dt>

            <dd>
              {{ reindexResult.total_chunks }}
            </dd>
          </div>

          <div>
            <dt>Vectors</dt>

            <dd>
              {{ reindexResult.vectors_stored }}
            </dd>
          </div>

          <div>
            <dt>Cached embeddings</dt>

            <dd>
              {{ reindexResult.cached_embeddings_reused }}
            </dd>
          </div>

          <div>
            <dt>New embeddings</dt>

            <dd>
              {{ reindexResult.new_embeddings_generated }}
            </dd>
          </div>

          <div>
            <dt>Cache hit rate</dt>

            <dd>{{ reindexResult.cache_hit_rate }}%</dd>
          </div>
        </dl>
      </div>
    </section>

    <section class="admin-card">
      <div class="section-heading">
        <div>
          <h3>Query Metrics</h3>

          <p>Performance and error statistics recorded</p>
        </div>

        <button type="button" :disabled="loadingMetrics" @click="loadMetrics">
          {{ loadingMetrics ? 'Refreshing...' : 'Refresh Metrics' }}
        </button>
      </div>

      <p v-if="!metrics && loadingMetrics">Loading metrics...</p>

      <div v-if="metrics" class="metrics-grid">
        <div>
          <span>Total queries</span>
          <strong>
            {{ metrics.total_queries }}
          </strong>
        </div>

        <div>
          <span>Successful</span>
          <strong>
            {{ metrics.successful_queries }}
          </strong>
        </div>

        <div>
          <span>Failed queries</span>
          <strong>
            {{ metrics.failed_queries }}
          </strong>
        </div>

        <div>
          <span>No results</span>
          <strong>
            {{ metrics.no_result_queries }}
          </strong>
        </div>

        <div>
          <span>Median latency</span>
          <strong>
            {{ formatLatency(metrics.median_latency_ms) }}
          </strong>
        </div>

        <div>
          <span>P95 latency</span>
          <strong>
            {{ formatLatency(metrics.p95_latency_ms) }}
          </strong>
        </div>
      </div>

      <div v-if="metrics" class="error-summary">
        <h4>Administrative Failure Counts</h4>

        <div class="error-count-row">
          <span>Total operation failures</span>

          <strong>
            {{ metrics.total_operation_failures }}
          </strong>
        </div>

        <div
          v-for="(count, operation) in metrics.operation_failure_counts"
          :key="operation"
          class="error-count-row"
        >
          <span>
            {{ operation.replaceAll('_', ' ') }}
          </span>

          <strong>
            {{ count }}
          </strong>
        </div>

        <p v-if="!metrics.total_operation_failures" class="section-description">
          No administrative failures recorded
        </p>
      </div>

      <div v-if="metrics && Object.keys(metrics.error_counts).length" class="error-summary">
        <h4>All Error Counts</h4>

        <div v-for="(count, type) in metrics.error_counts" :key="type" class="error-count-row">
          <span>
            {{ type }}
          </span>

          <strong>
            {{ count }}
          </strong>
        </div>
      </div>
    </section>
  </main>
</template>

<script setup>
import { onMounted, ref } from 'vue'

const documents = ref([])

const loadingDocuments = ref(false)
const uploading = ref(false)
const reindexing = ref(false)

const deletingFilename = ref(null)

const selectedFile = ref(null)
const fileInput = ref(null)

const message = ref('')
const error = ref('')

const reindexRequired = ref(false)
const reindexResult = ref(null)

const metrics = ref(null)
const loadingMetrics = ref(false)

async function loadDocuments() {
  loadingDocuments.value = true
  error.value = ''

  try {
    const response = await fetch('/api/documents')

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'Could not load documents.')
    }

    documents.value = data.documents
  } catch (requestError) {
    error.value = requestError.message || 'Could not load documents.'
  } finally {
    loadingDocuments.value = false
  }
}

function handleFileChange(event) {
  const files = event.target.files

  if (!files.length) {
    selectedFile.value = null
    return
  }

  const file = files[0]

  message.value = ''
  error.value = ''

  const extension = file.name.split('.').pop().toLowerCase()

  const supportedExtensions = ['pdf', 'txt', 'docx']

  if (!supportedExtensions.includes(extension)) {
    selectedFile.value = null

    error.value = 'Only PDF, TXT, and DOCX files are supported.'

    event.target.value = ''

    return
  }

  selectedFile.value = file
}

async function uploadDocument() {
  if (!selectedFile.value) {
    error.value = 'Please choose a PDF, TXT, or DOCX document.'

    return
  }

  uploading.value = true

  error.value = ''
  message.value = ''

  try {
    const formData = new FormData()

    formData.append('file', selectedFile.value)

    const response = await fetch('/api/documents/upload', {
      method: 'POST',
      body: formData,
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'The document could not be uploaded.')
    }

    message.value = `${data.filename} uploaded successfully.`

    reindexRequired.value = data.reindex_required

    // The previous index statistics are now stale.
    reindexResult.value = null

    selectedFile.value = null

    if (fileInput.value) {
      fileInput.value.value = ''
    }

    await loadDocuments()
  } catch (requestError) {
    error.value = requestError.message || 'The document could not be uploaded.'
  } finally {
    uploading.value = false
  }
}

async function deleteDocument(filename) {
  const confirmed = window.confirm(
    `Delete "${filename}"?\n\n` + 'You will need to re-index Guidely after deleting it.',
  )

  if (!confirmed) {
    return
  }

  deletingFilename.value = filename

  error.value = ''
  message.value = ''

  try {
    const response = await fetch(`/api/documents/${encodeURIComponent(filename)}`, {
      method: 'DELETE',
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'The document could not be deleted.')
    }

    message.value = `${data.filename} deleted successfully.`

    reindexRequired.value = data.reindex_required

    // The displayed index statistics no longer describe
    // the current set of documents.
    reindexResult.value = null

    await loadDocuments()
  } catch (requestError) {
    error.value = requestError.message || 'The document could not be deleted.'
  } finally {
    deletingFilename.value = null
  }
}

async function reindexDocuments() {
  reindexing.value = true

  error.value = ''
  message.value = ''
  reindexResult.value = null

  try {
    const response = await fetch('/api/reindex', {
      method: 'POST',
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'Re-indexing failed.')
    }

    reindexResult.value = data

    reindexRequired.value = false

    message.value = 'Document index rebuilt successfully.'
  } catch (requestError) {
    error.value = requestError.message || 'Re-indexing failed.'
  } finally {
    reindexing.value = false
  }
}

async function loadMetrics() {
  loadingMetrics.value = true

  error.value = ''

  try {
    const response = await fetch('/api/metrics')

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'Could not load metrics.')
    }

    metrics.value = data
  } catch (requestError) {
    error.value = requestError.message || 'Could not load metrics.'
  } finally {
    loadingMetrics.value = false
  }
}

function formatLatency(milliseconds) {
  if (milliseconds === null) {
    return 'No data'
  }

  if (milliseconds < 1000) {
    return `${milliseconds.toFixed(0)} ms`
  }

  const seconds = milliseconds / 1000

  return `${seconds.toFixed(2)} s`
}

function formatFileSize(bytes) {
  const kilobytes = bytes / 1024

  if (kilobytes < 1024) {
    return `${kilobytes.toFixed(2)} KB`
  }

  const megabytes = kilobytes / 1024

  return `${megabytes.toFixed(2)} MB`
}

onMounted(() => {
  loadDocuments()
  loadMetrics()
})
</script>
