// The reader's choice of theme (theme-switch). Until there is one, the page follows the system's setting.

export type Theme = "light" | "dark";

/** Where the choice is kept in the browser. The name is the app's own, because an origin's storage is shared. */
export const THEME_KEY = "repolens-theme";

/**
 * Puts a stored choice on <html> as data-theme. The layout renders it inline in <head>, so it runs before the body
 * is parsed, and the first paint is already in the chosen theme. It takes only a theme: any other value leaves the
 * system's setting in charge. So does storage that refuses access, which is what the catch is for.
 */
export const themeScript = `try{var t=localStorage.getItem("${THEME_KEY}");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;
