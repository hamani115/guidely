<template>
  <main class="admin-page">
    <section class="hero">
      <h2>Document Administration</h2>

      <p>
        Manage the documents available to Guidely and rebuild the search index when documents
        change.
      </p>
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

          <p>PDFs currently available to Guidely.</p>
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
      <h3>Upload PDF</h3>

      <p class="section-description">
        Add a new document to Guidely. After uploading, rebuild the index before searching the new
        document.
      </p>

      <div class="upload-controls">
        <input
          ref="fileInput"
          type="file"
          accept=".pdf,application/pdf"
          :disabled="uploading"
          @change="handleFileChange"
        />

        <button type="button" :disabled="uploading || !selectedFile" @click="uploadDocument">
          {{ uploading ? 'Uploading...' : 'Upload PDF' }}
        </button>
      </div>
    </section>

    <section class="admin-card">
      <div class="section-heading">
        <div>
          <h3>Search Index</h3>

          <p>Rebuild the FAISS index using the current documents.</p>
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

  selectedFile.value = files[0]

  message.value = ''
  error.value = ''
}

async function uploadDocument() {
  if (!selectedFile.value) {
    error.value = 'Please choose a PDF file.'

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

function formatFileSize(bytes) {
  const megabytes = bytes / (1024 * 1024)

  return `${megabytes.toFixed(2)} MB`
}

onMounted(() => {
  loadDocuments()
})
</script>
