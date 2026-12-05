/* MailFlow – dynamic behaviour for every page. */
(function () {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const csrfToken = () => ($('input[name=csrfmiddlewaretoken]') || {}).value;

  /* ---------- Helpers ---------- */
  function toast(text, level = 'info', ms = 3500) {
    const el = document.createElement('div');
    el.className = `toast ${level}`;
    el.textContent = text;
    $('#toasts').appendChild(el);
    setTimeout(() => {
      el.classList.add('out');
      el.addEventListener('animationend', () => el.remove());
    }, ms);
  }

  async function postForm(url, data) {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'X-CSRFToken': csrfToken(), 'X-Requested-With': 'fetch' },
      body: data,
    });
    let json = {};
    try { json = await res.json(); } catch (e) { /* non-JSON error page */ }
    if (!res.ok && !json.errors) throw new Error(`Server error ${res.status}`);
    return json;
  }

  function showErrors(form, errors = {}) {
    $$('[data-error-for]', form).forEach((p) => { p.textContent = ''; });
    $$('.invalid', form).forEach((i) => i.classList.remove('invalid'));
    Object.entries(errors).forEach(([field, msgs]) => {
      const input = form.elements[field];
      if (input && input.classList) input.classList.add('invalid');
      const slot = $(`[data-error-for="${field}"]`, form) || $('[data-error-for="__all__"]', form);
      if (slot) slot.textContent = msgs.join(' ');
    });
  }

  function bump(el) {
    el.classList.remove('bump');
    void el.offsetWidth; // restart animation
    el.classList.add('bump');
  }

  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  /* ---------- Page load events ---------- */
  window.addEventListener('load', () => {
    document.body.classList.add('loaded');
    animateCounters();
    const serverMessages = $('#server-messages');
    if (serverMessages) {
      JSON.parse(serverMessages.textContent).forEach((m) => toast(m.text, m.level));
    }
  });

  function animateCounters() {
    $$('[data-count]').forEach((el) => {
      const target = parseInt(el.dataset.count, 10) || 0;
      const duration = 900;
      const start = performance.now();
      const step = (now) => {
        const t = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - t, 3);
        el.textContent = Math.round(target * eased);
        if (t < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  }

  /* ---------- Search filters ---------- */
  function bindSearch(input, items) {
    if (!input) return;
    input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      items().forEach((li) => li.classList.toggle('hidden-by-search', !li.dataset.search.includes(q)));
    });
  }

  /* ---------- Contacts page ---------- */
  function initContacts() {
    const form = $('#contact-form');
    if (!form) return;
    const list = $('#contact-list');
    const count = $('#contact-count');
    const empty = $('#contacts-empty');

    const refreshCount = () => {
      const n = $$('.contact', list).length;
      count.textContent = n;
      bump(count);
      empty.hidden = n > 0;
    };

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = $('button[type=submit]', form);
      btn.classList.add('loading');
      try {
        const json = await postForm(form.action, new FormData(form));
        if (!json.ok) { showErrors(form, json.errors); return; }
        showErrors(form);
        const c = json.contact;
        const li = document.createElement('li');
        li.className = 'contact enter';
        li.dataset.id = c.id;
        li.dataset.search = `${c.name.toLowerCase()} ${c.email}`;
        li.innerHTML = `
          <span class="avatar">${escapeHtml(c.name.charAt(0).toUpperCase())}</span>
          <span class="contact-info"><strong>${escapeHtml(c.name)}</strong><small>${escapeHtml(c.email)}</small></span>
          <a class="btn btn-sm" href="${list.dataset.composeUrl}?to=${c.id}">Email</a>
          <button class="btn btn-sm btn-ghost-bad" data-delete title="Delete">✕</button>`;
        list.prepend(li);
        setTimeout(() => li.classList.remove('enter'), 1200);
        form.reset();
        form.elements.name.focus();
        refreshCount();
        toast(`${c.name} added to the list`, 'success');
      } catch (err) {
        toast(err.message, 'error');
      } finally {
        btn.classList.remove('loading');
      }
    });

    list.addEventListener('click', async (e) => {
      const btn = e.target.closest('[data-delete]');
      if (!btn) return;
      const li = btn.closest('.contact');
      const name = $('strong', li).textContent;
      if (!confirm(`Delete ${name}?`)) return;
      try {
        await postForm(list.dataset.deleteUrl.replace('/0/', `/${li.dataset.id}/`), new FormData());
        li.classList.add('leave');
        li.addEventListener('animationend', () => { li.remove(); refreshCount(); }, { once: true });
        toast(`${name} removed`);
      } catch (err) {
        toast(err.message, 'error');
      }
    });

    bindSearch($('#contact-search'), () => $$('.contact', list));

    // CSV drag & drop
    const zone = $('#dropzone');
    const fileInput = $('input[type=file]', zone);
    const importBtn = $('#import-btn');
    const setFile = (file) => {
      $('.dropzone-text', zone).textContent = file ? `Selected: ${file.name}` : 'Drop a .csv file here or browse';
      zone.classList.toggle('has-file', !!file);
      importBtn.disabled = !file;
    };
    fileInput.addEventListener('change', () => setFile(fileInput.files[0]));
    ['dragenter', 'dragover'].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add('drag'); }));
    ['dragleave', 'drop'].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove('drag'); }));
    zone.addEventListener('drop', (e) => {
      if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        setFile(fileInput.files[0]);
      }
    });
  }

  /* ---------- Compose page ---------- */
  function initCompose() {
    const form = $('#compose-form');
    if (!form) return;
    const contacts = JSON.parse($('#contacts-data').textContent);
    const byId = Object.fromEntries(contacts.map((c) => [String(c.id), c]));
    const subject = $('#subject');
    const body = $('#body');
    const boxes = () => $$('input[name=recipients]', form);
    const selected = () => boxes().filter((b) => b.checked).map((b) => byId[b.value]);
    let previewIndex = 0;

    // Same placeholders as mailer/services.py personalize()
    const personalize = (text, c, highlight) => {
      const values = { name: c.name, first_name: c.name.trim().split(/\s+/)[0] || '', email: c.email };
      return escapeHtml(text).replace(/\{(name|first_name|email)\}/g, (_, key) =>
        highlight ? `<mark class="ph">${escapeHtml(values[key])}</mark>` : escapeHtml(values[key]));
    };

    function renderPreview() {
      const list = selected();
      const contact = list.length ? list[previewIndex % list.length] : contacts[0];
      $('#preview-to').textContent = `${contact.name} <${contact.email}>` + (list.length ? `  (${(previewIndex % list.length) + 1} of ${list.length})` : '  (example)');
      $('#preview-subject').innerHTML = subject.value ? personalize(subject.value, contact, true) : '—';
      $('#preview-body').innerHTML = body.value
        ? personalize(body.value, contact, true)
        : '<span class="muted">Start typing to see the message…</span>';
      $('#char-count').textContent = `${body.value.length} characters`;
    }

    function renderSelection() {
      const n = selected().length;
      const pill = $('#selected-count');
      pill.textContent = n;
      bump(pill);
      $('#select-all').checked = n === boxes().length;
      $('#select-all').indeterminate = n > 0 && n < boxes().length;
      previewIndex = 0;
      renderPreview();
    }

    subject.addEventListener('input', renderPreview);
    body.addEventListener('input', renderPreview);
    boxes().forEach((b) => b.addEventListener('change', renderSelection));
    $('#select-all').addEventListener('change', (e) => {
      boxes().filter((b) => !b.closest('li').classList.contains('hidden-by-search'))
        .forEach((b) => { b.checked = e.target.checked; });
      renderSelection();
    });
    bindSearch($('#recipient-search'), () => $$('#recipient-list li'));

    const step = (d) => {
      const n = selected().length || 1;
      previewIndex = (previewIndex + d + n) % n;
      renderPreview();
      const win = $('.mail-window');
      win.classList.remove('flash'); void win.offsetWidth; win.classList.add('flash');
    };
    $('#prev-recipient').addEventListener('click', () => step(-1));
    $('#next-recipient').addEventListener('click', () => step(1));

    // Placeholder chips insert text at the cursor of the last focused field
    let lastField = body;
    [subject, body].forEach((f) => f.addEventListener('focus', () => { lastField = f; }));
    $$('[data-insert]').forEach((chip) => chip.addEventListener('click', () => {
      const t = chip.dataset.insert;
      const s = lastField.selectionStart ?? lastField.value.length;
      const e = lastField.selectionEnd ?? s;
      lastField.setRangeText(t, s, e, 'end');
      lastField.focus();
      renderPreview();
    }));

    // Sending: create the campaign, then send to each recipient one by one
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = $('#send-btn');
      btn.disabled = true;
      btn.classList.add('loading');
      try {
        const created = await postForm(form.action, new FormData(form));
        if (!created.ok) {
          showErrors(form, created.errors);
          toast('Please fix the highlighted fields', 'error');
          return;
        }
        showErrors(form);
        await sendAll(created.campaign, created.recipients);
      } catch (err) {
        toast(err.message, 'error');
      } finally {
        btn.disabled = false;
        btn.classList.remove('loading');
      }
    });

    async function sendAll(campaignId, recipients) {
      const card = $('#progress-card');
      const bar = $('#progress-bar');
      const log = $('#send-log');
      const text = $('#progress-text');
      const link = $('#progress-link');
      card.hidden = false;
      log.innerHTML = '';
      link.hidden = true;
      bar.classList.remove('done');
      bar.style.width = '0';
      $('#progress-title').textContent = 'Sending…';
      card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

      let ok = 0; let failed = 0;
      for (let i = 0; i < recipients.length; i++) {
        const r = recipients[i];
        const url = form.dataset.sendUrl.replace('/0/send/0/', `/${campaignId}/send/${r.id}/`);
        let result;
        try {
          result = await postForm(url, new FormData());
        } catch (err) {
          result = { ok: false, email: r.email, error: err.message };
        }
        result.ok ? ok++ : failed++;
        const li = document.createElement('li');
        li.className = result.ok ? 'ok' : 'fail';
        li.textContent = result.ok ? `${r.name} <${r.email}>` : `${r.email} — ${result.error}`;
        log.appendChild(li);
        log.scrollTop = log.scrollHeight;
        bar.style.width = `${((i + 1) / recipients.length) * 100}%`;
        text.textContent = `${i + 1} / ${recipients.length}`;
        await new Promise((res) => setTimeout(res, 250)); // keep the animation readable
      }
      bar.classList.add('done');
      $('#progress-title').textContent = failed ? `Done: ${ok} sent, ${failed} failed` : `All ${ok} emails sent!`;
      link.href = form.dataset.detailUrl.replace('/0/', `/${campaignId}/`);
      link.hidden = false;
      toast(failed ? `${failed} email(s) failed` : `${ok} email(s) sent`, failed ? 'error' : 'success');
      // Clear the form so the same campaign is not created again by a second click.
      form.reset();
      renderSelection();
    }

    renderSelection();
  }

  document.addEventListener('DOMContentLoaded', () => {
    initContacts();
    initCompose();
  });
})();
