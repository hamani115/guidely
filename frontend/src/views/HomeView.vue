<template>
  <main class="search-page">
    <section class="hero">
      <h2>Ask Guidely</h2>

      <p>
        Ask a question about the indexed university documents. Guidely will answer using the
        retrieved sources.
      </p>
    </section>

    <section class="question-card">
      <form @submit.prevent="askQuestion">
        <label for="question"> Your question </label>

        <textarea
          id="question"
          v-model="question"
          rows="4"
          placeholder="Example: What are the objectives of the Master of Science in Cybersecurity program?"
          :disabled="loading"
        />

        <button type="submit" :disabled="loading">
          {{ loading ? 'Searching...' : 'Ask Guidely' }}
        </button>
      </form>
    </section>

    <p v-if="error" class="error-message">
      {{ error }}
    </p>

    <section v-if="answer" class="answer-card">
      <h3>Answer</h3>

      <div class="answer-text">
        {{ answer }}
      </div>
    </section>

    <section v-if="sources.length" class="sources-section">
      <h3>Sources</h3>

      <div class="sources-list">
        <article
          v-for="(source, index) in sources"
          :key="source.vector_id ?? `${source.source}-${source.chunk_index}`"
          class="source-card"
        >
          <div class="source-header">
            <strong>
              [{{ index + 1 }}]
              {{ source.source }}
            </strong>

            <span> Page {{ source.page }} </span>
          </div>

          <p v-if="source.title" class="source-title">
            {{ source.title }}
          </p>

          <p v-if="source.section" class="source-section">
            {{ source.section }}
          </p>

          <p class="source-text">
            {{ source.text }}
          </p>

          <small>
            Similarity score:
            {{ source.score.toFixed(4) }}
          </small>
        </article>
      </div>
    </section>
  </main>
</template>

<script setup>
import { ref } from 'vue'

const question = ref('')
const answer = ref('')
const sources = ref([])

const loading = ref(false)
const error = ref('')

async function askQuestion() {
  const cleanQuestion = question.value.trim()

  if (!cleanQuestion) {
    error.value = 'Please enter a question.'
    return
  }

  loading.value = true
  error.value = ''
  answer.value = ''
  sources.value = []

  try {
    const response = await fetch('/api/ask', {
      method: 'POST',

      headers: {
        'Content-Type': 'application/json',
      },

      body: JSON.stringify({
        question: cleanQuestion,
        k: 3,
      }),
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'The request failed.')
    }

    answer.value = data.answer
    sources.value = data.sources
  } catch (requestError) {
    error.value = requestError.message || 'Guidely could not answer the question.'
  } finally {
    loading.value = false
  }
}
</script>