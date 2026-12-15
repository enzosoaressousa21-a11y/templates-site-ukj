const filterButtons = document.querySelectorAll('.filter-btn');
const searchInput = document.getElementById('searchInput');
const cards = document.querySelectorAll('.card');

let activeCategory = 'all';

function applyFilters() {
  const query = searchInput.value.trim().toLowerCase();

  cards.forEach((card) => {
    const matchesCategory =
      activeCategory === 'all' || card.dataset.category === activeCategory;
    const title = (card.dataset.title || '').toLowerCase();
    const matchesSearch = !query || title.includes(query);

    card.classList.toggle('hidden', !(matchesCategory && matchesSearch));
  });
}

filterButtons.forEach((button) => {
  button.addEventListener('click', () => {
    filterButtons.forEach((btn) => btn.classList.remove('active'));
    button.classList.add('active');
    activeCategory = button.dataset.filter;
    applyFilters();
  });
});

searchInput.addEventListener('input', applyFilters);

const modal = document.getElementById('previewModal');
const modalImage = document.getElementById('modalImage');
const modalTitle = document.getElementById('modalTitle');
const modalClose = document.getElementById('modalClose');
const modalBackdrop = document.getElementById('modalBackdrop');

function closeModal() {
  modal.classList.remove('open');
  modal.setAttribute('aria-hidden', 'true');
  modalImage.src = '';
}

document.querySelectorAll('.preview-trigger').forEach((trigger) => {
  trigger.addEventListener('click', () => {
    modalImage.src = trigger.dataset.img;
    modalImage.alt = trigger.dataset.title;
    modalTitle.textContent = trigger.dataset.title;
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
  });
});

modalClose.addEventListener('click', closeModal);
modalBackdrop.addEventListener('click', closeModal);
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && modal.classList.contains('open')) {
    closeModal();
  }
});
