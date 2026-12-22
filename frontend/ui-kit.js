import Swal from 'sweetalert2/dist/sweetalert2.esm.js';
import 'sweetalert2/dist/sweetalert2.css';
import Toastify from 'toastify-js';
import 'toastify-js/src/toastify.css';
import '@fontsource-variable/inter/index.css';

export const dialogOpen = () => Swal.isVisible();
export const dismiss = () => Swal.close();

function glyph(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '#i-' + name);
  svg.append(use);
  return svg;
}

export async function ask({ title, description, action, subject, danger = false, labels }) {
  const body = document.createElement('div');
  if (subject) {
    const name = document.createElement('strong');
    name.textContent = subject;
    body.append(name);
  }
  const detail = document.createElement('p');
  detail.textContent = description;
  body.append(detail);
  const result = await Swal.fire({
    titleText: title, html: body, icon: 'question',
    iconHtml: glyph(danger ? 'trash' : labels ? 'link' : 'film').outerHTML,
    customClass: {
      popup: 'studio-dialog' + (danger ? ' is-danger' : ''),
      cancelButton: 'button', confirmButton: 'button ' + (danger ? 'button-danger' : 'button-primary'),
    },
    heightAuto: false, buttonsStyling: false, showCancelButton: true,
    reverseButtons: true, focusCancel: !labels, focusConfirm: false,
    cancelButtonText: 'Hủy', confirmButtonText: action,
    showCloseButton: true, closeButtonAriaLabel: 'Đóng', returnFocus: true,
    ...(labels && {
      input: 'text', inputValue: labels.join(', '),
      inputAttributes: { 'aria-label': 'Nhãn mạng liên kết', autocomplete: 'off' },
      inputPlaceholder: 'Ví dụ: Điện, Giao thông, Nước',
      inputValidator(value) {
        const count = value.split(',').filter(s => s.trim()).length;
        if (count < 2 || count > 6) return 'Nhập từ 2 đến 6 nhãn, cách nhau bằng dấu phẩy.';
      },
    }),
  });
  return result.isConfirmed ? result.value : null;
}

const visible = new Map();
export function notify(message, kind = 'success') {
  if (visible.has(message)) return;
  if (visible.size >= 3) {
    const [key, oldest] = visible.entries().next().value;
    visible.delete(key);
    oldest.hideToast();
  }
  const node = document.createElement('div');
  node.className = 'notice-body';
  node.append(glyph(kind === 'success' ? 'check' : 'info'), document.createTextNode(message));
  const notice = Toastify({
    node, close: true, className: 'studio-toast ' + kind,
    gravity: 'bottom', position: 'right', duration: kind === 'error' ? 8500 : 4000,
    stopOnFocus: true, ariaLive: kind === 'error' ? 'assertive' : 'polite',
    callback() { if (visible.get(message) === notice) visible.delete(message); },
  });
  visible.set(message, notice);
  notice.showToast();
  const close = notice.toastElement.querySelector('.toast-close');
  close.setAttribute('aria-label', 'Đóng thông báo');
  close.replaceChildren(glyph('close'));
}
