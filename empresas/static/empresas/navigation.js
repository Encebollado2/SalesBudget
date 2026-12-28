(() => {
    const toggle = document.querySelector('.menu-toggle');
    const nav = document.querySelector('#navigation');
    if (!toggle || !nav) return;
    toggle.hidden = false;
    nav.classList.add('collapsible');
    function setOpen(open) {
        toggle.setAttribute('aria-expanded', String(open));
        nav.classList.toggle('open', open);
    }
    toggle.addEventListener('click', () => setOpen(toggle.getAttribute('aria-expanded') !== 'true'));
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
            setOpen(false);
            toggle.focus();
        }
    });
    window.matchMedia('(min-width: 901px)').addEventListener('change', () => setOpen(false));
})();
