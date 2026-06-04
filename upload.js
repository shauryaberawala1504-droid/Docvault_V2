/* ── Upload page JS ── */
let selectedFiles = [];

const dropZone   = document.getElementById('dropZone');
const fileInput  = document.getElementById('fileInput');
const filesList  = document.getElementById('selectedFiles');
const submitBtn  = document.getElementById('submitBtn');
const uploadForm = document.getElementById('uploadForm');
const uploadError= document.getElementById('uploadError');

// ── Drag & drop ──
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('over'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('over');
  addFiles([...e.dataTransfer.files]);
});

fileInput.addEventListener('change', () => {
  addFiles([...fileInput.files]);
  fileInput.value = '';
});

function addFiles(files) {
  for (const f of files) {
    if (selectedFiles.length >= 20) {
      setError('Maximum 20 files allowed.');
      break;
    }
    // Deduplicate by name+size
    const exists = selectedFiles.some(x => x.name === f.name && x.size === f.size);
    if (!exists) selectedFiles.push(f);
  }
  renderFiles();
  clearError();
}

function removeFile(idx) {
  selectedFiles.splice(idx, 1);
  renderFiles();
}

function fmtSize(b) {
  if (b < 1024) return b + ' B';
  if (b < 1024**2) return (b/1024).toFixed(1) + ' KB';
  return (b/1024**2).toFixed(1) + ' MB';
}

function fileIcon(name) {
  const ext = name.split('.').pop().toLowerCase();
  const map = { pdf:'📄', doc:'📝', docx:'📝', xls:'📊', xlsx:'📊',
                ppt:'📑', pptx:'📑', zip:'🗜', rar:'🗜', '7z':'🗜',
                jpg:'🖼', jpeg:'🖼', png:'🖼', gif:'🖼', mp4:'🎬',
                mp3:'🎵', txt:'📃', csv:'📊', json:'📋' };
  return map[ext] || '📁';
}

function renderFiles() {
  filesList.innerHTML = '';
  selectedFiles.forEach((f, i) => {
    const li = document.createElement('li');
    li.className = 'selected-file';
    li.innerHTML = `
      <span>${fileIcon(f.name)}</span>
      <span class="fname">${escHtml(f.name)}</span>
      <span class="fsize">${fmtSize(f.size)}</span>
      <span class="fremove" onclick="removeFile(${i})" title="Remove">✕</span>
    `;
    filesList.appendChild(li);
  });
}

function escHtml(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ── Passkey generator ──
function genPasskey() {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let pk = '';
  for (let i = 0; i < 8; i++) pk += chars[Math.floor(Math.random() * chars.length)];
  document.getElementById('passkey').value = pk;
}

// ── Form submit ──
uploadForm.addEventListener('submit', async e => {
  e.preventDefault();
  clearError();

  if (selectedFiles.length === 0) { setError('Please add at least one file.'); return; }

  const passkey = document.getElementById('passkey').value.trim();
  if (!passkey) { setError('Please set a passkey.'); return; }

  submitBtn.disabled = true;
  document.getElementById('submitLabel').textContent = 'Uploading…';

  const fd = new FormData(uploadForm);
  // Replace file input with actual selected files
  fd.delete('files');
  selectedFiles.forEach(f => fd.append('files', f));

  try {
    const res  = await fetch('/upload', { method: 'POST', body: fd });
    const data = await res.json();

    if (data.ok) {
      showSuccess(data);
    } else {
      setError(data.msg || 'Upload failed.');
    }
  } catch (err) {
    setError('Network error. Please try again.');
  } finally {
    submitBtn.disabled = false;
    document.getElementById('submitLabel').textContent = 'Upload Bundle →';
  }
});

function showSuccess(data) {
  document.getElementById('successMsg').textContent =
    `${data.file_count} file${data.file_count !== 1 ? 's' : ''} uploaded successfully!`;
  document.getElementById('shareUrl').value = data.author_url;
  document.getElementById('viewLink').href = data.author_url;

  const pkRow = document.getElementById('sharePasskeyRow');
  const pk = document.getElementById('passkey').value.trim();
  pkRow.innerHTML = `
    <div class="passkey-display-label" style="margin-top:12px">Passkey to share with recipients</div>
    <div class="passkey-display">${escHtml(pk)}</div>
  `;

  if (data.email_sent) {
    document.getElementById('successMsg').textContent += ' Email notification sent!';
  }

  document.getElementById('successModal').classList.remove('hidden');
}

function copyUrl() {
  const el = document.getElementById('shareUrl');
  el.select();
  navigator.clipboard.writeText(el.value).catch(() => document.execCommand('copy'));
  const btn = document.querySelector('.copy-btn');
  btn.textContent = 'Copied!';
  setTimeout(() => btn.textContent = 'Copy', 2000);
}

function resetForm() {
  document.getElementById('successModal').classList.add('hidden');
  uploadForm.reset();
  selectedFiles = [];
  renderFiles();
}

function setError(msg)  { uploadError.textContent = msg; }
function clearError()   { uploadError.textContent = ''; }
