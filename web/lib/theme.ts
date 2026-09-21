// Shared by the server layout (boot script) and the client toggles, so it lives in a neutral module.

export const THEME_KEY = "fd-theme";
export const NAV_KEY = "fd-nav";

/**
 * Inline script run before first paint, so a remembered choice never flashes. Only an explicit
 * "dark" choice is applied (cream otherwise, whatever the operating system says), and the sidebar
 * starts collapsed only if it was collapsed last time.
 */
export const bootScript = `try{var d=document.documentElement;if(localStorage.getItem("${THEME_KEY}")==="dark")d.dataset.theme="dark";if(localStorage.getItem("${NAV_KEY}")==="rail")d.dataset.nav="rail"}catch(e){}`;
