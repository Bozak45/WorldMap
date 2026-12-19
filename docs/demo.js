const buttons = document.querySelectorAll('[data-view]');
const caption = document.querySelector('#caption');
for (const button of buttons) {
  button.addEventListener('click', () => {
    for (const other of buttons) {
      const active = other === button;
      other.setAttribute('aria-pressed', String(active));
      document.getElementById(other.dataset.view).hidden = !active;
    }
    const aerial = button.dataset.view === 'relief';
    document.querySelector('.scope').classList.toggle('aerial', aerial);
    caption.textContent = aerial ? 'Vue aérienne en jeu · © Bozak45' : 'Xaero’s World Map · © Bozak45';
  });
}
