// Shared by the server layout (boot script) and the client toggle, so it lives in a neutral module.

export const THEME_KEY = "fd-theme";

/**
 * Inline script run before first paint. Only an explicit "dark" choice is ever applied;
 * anything else leaves the default cream theme, regardless of the operating system setting.
 */
export const themeBootScript = `try{if(localStorage.getItem("${THEME_KEY}")==="dark")document.documentElement.dataset.theme="dark"}catch(e){}`;
