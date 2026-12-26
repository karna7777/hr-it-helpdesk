const $ = selector => document.querySelector(selector)
const chat = $('#chat')
const input = $('input')
const mic = $('#speak')
const notice = $('#notice')
let recorder, timer, speaking

function element(tag, text) {
  const node = document.createElement(tag)
  node.textContent = text
  return node
}

function scrollDown() {
  $('main').scrollTop = $('main').scrollHeight
}

function stopReading() {
  window.speechSynthesis?.cancel()
  if (speaking) speaking.querySelector('use').setAttribute('href', '#sound')
  speaking = null
}

function readAnswer(text, button) {
  if (!window.speechSynthesis) {
    notice.textContent = 'Speech playback is unavailable in this browser.'
    return
  }
  const alreadyPlaying = speaking === button
  stopReading()
  if (alreadyPlaying) return
  const speech = new SpeechSynthesisUtterance(text)
  speech.lang = 'en-US'
  speech.onend = speech.onerror = () => {
    if (speaking === button) stopReading()
  }
  speaking = button
  button.querySelector('use').setAttribute('href', '#stop')
  speechSynthesis.speak(speech)
}

function showReply(data, voice) {
  const question = element('p', data.question)
  question.className = 'question'
  const reply = document.createElement('article')
  reply.innerHTML = `<div><img width="35" src="/buddy.svg" alt="">Deskbuddy
    <button aria-label="Play or stop answer"><svg><use href="#sound"/></svg></button></div>`
  reply.append(element('p', data.answer))
  if (data.excerpt) {
    const details = document.createElement('details')
    details.append(element('summary', data.source), element('blockquote', data.excerpt))
    details.ontoggle = scrollDown
    reply.append(details)
  } else if (data.source) {
    reply.append(element('small', data.source))
  }

  const play = reply.querySelector('button')
  play.onclick = () => readAnswer(data.answer, play)
  chat.append(question, reply)
  if (voice) play.click()
}

function setBusy(busy) {
  document.querySelectorAll('button, input').forEach(el => el.disabled = busy)
}

async function submit(question, audio) {
  stopReading()
  setBusy(true)
  notice.textContent = ''
  $('#welcome').hidden = true
  chat.hidden = false
  const pending = element('p', audio ? 'Transcribing your question…' : 'Checking…')
  chat.append(pending)
  scrollDown()
  try {
    const response = await fetch(audio ? '/voice' : '/ask', {
      method: 'POST',
      headers: {'Content-Type': audio ? audio.type : 'application/json'},
      body: audio || JSON.stringify({question})
    })
    const data = await response.json()
    if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Check your question and try again.')
    // Display only the redacted transcript returned by the server.
    showReply(data, audio)
    if (!audio) input.value = ''
  } catch (error) {
    notice.textContent = error.message
    if (chat.children.length === 1) $('#welcome').hidden = false
  } finally {
    pending.remove()
    setBusy(false)
    scrollDown()
    if (!audio) input.focus()
  }
}

$('form').onsubmit = event => {
  event.preventDefault()
  if (input.value.trim()) submit(input.value.trim())
}
$('#ideas').querySelectorAll('button').forEach(button => {
  button.onclick = () => submit(button.textContent)
})
$('#reset').onclick = () => {
  stopReading()
  chat.replaceChildren()
  chat.hidden = true
  $('#welcome').hidden = false
  input.value = ''
  notice.textContent = ''
}

mic.onclick = async () => {
  if (recorder?.state === 'recording') {
    recorder.stop()
    return
  }
  stopReading()
  setBusy(true)
  let stream
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio: true})
    recorder = new MediaRecorder(stream)
    const chunks = []
    recorder.ondataavailable = event => chunks.push(event.data)
    recorder.onstop = () => {
      clearTimeout(timer)
      stream.getTracks().forEach(track => track.stop())
      mic.classList.remove('recording')
      mic.querySelector('use').setAttribute('href', '#mic')
      mic.querySelector('span').textContent = 'Speak'
      mic.title = 'Record a voice question'
      submit('', new Blob(chunks, {type: recorder.mimeType}))
    }
    recorder.start()
    mic.disabled = false
    mic.classList.add('recording')
    mic.querySelector('use').setAttribute('href', '#stop')
    mic.querySelector('span').textContent = 'Stop'
    mic.title = 'Stop recording and send'
    notice.textContent = 'Listening… Press stop to send. Maximum 20 seconds.'
    timer = setTimeout(() => recorder.stop(), 20000)
  } catch {
    stream?.getTracks().forEach(track => track.stop())
    notice.textContent = 'Allow microphone access in your browser, or type your question.'
    setBusy(false)
  }
}
