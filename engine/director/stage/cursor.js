// Visible cursor for the recording: Playwright input never moves the X pointer.
(() => {
    const install = () => {
        if (document.getElementById('__demo_cursor')) {
            return;
        }
        const cursor = document.createElement('div');
        cursor.id = '__demo_cursor';
        cursor.innerHTML = '<svg width="34" height="34" viewBox="0 0 28 28"><path d="M4 2 L4 22 L9.2 17.2 L12.6 25 L16 23.5 L12.6 15.9 L19.6 15.9 Z" fill="#111" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/></svg>';
        Object.assign(cursor.style, {position: 'fixed', left: '-60px', top: '-60px', zIndex: 2147483647, pointerEvents: 'none',
            opacity: '0', transition: 'opacity .35s', transform: 'translate(-4px, -2px)', filter: 'drop-shadow(0 2px 3px rgba(0,0,0,.35))'});
        document.documentElement.appendChild(cursor);
        let hide;
        addEventListener('mousemove', (e) => {
            cursor.style.left = `${e.clientX}px`;
            cursor.style.top = `${e.clientY}px`;
            cursor.style.opacity = '1';
            clearTimeout(hide);
            hide = setTimeout(() => { cursor.style.opacity = '0'; }, 3500);
        }, true);
        addEventListener('mousedown', (e) => {
            const ring = document.createElement('div');
            Object.assign(ring.style, {position: 'fixed', left: `${e.clientX - 18}px`, top: `${e.clientY - 18}px`, width: '36px', height: '36px',
                borderRadius: '50%', border: '3px solid rgba(74,124,232,.9)', zIndex: 2147483646, pointerEvents: 'none',
                transition: 'transform .45s ease-out, opacity .45s ease-out', transform: 'scale(.4)', opacity: '1'});
            document.documentElement.appendChild(ring);
            requestAnimationFrame(() => { ring.style.transform = 'scale(1.4)'; ring.style.opacity = '0'; });
            setTimeout(() => ring.remove(), 600);
        }, true);
    };
    if (document.readyState === 'loading') {
        addEventListener('DOMContentLoaded', install);
    } else {
        install();
    }
})();
