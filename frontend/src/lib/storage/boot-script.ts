/**
 * Runs before first paint (inlined in the document head) so the page never flashes the wrong
 * theme. Mirrors `applyPreferences`; kept tiny and dependency-free.
 */
export const BOOT_SCRIPT = `(function(){try{var p=JSON.parse(localStorage.getItem("sage.v1.preferences")||"{}");var t=p.theme||"light";if(t==="system"&&p.v!==2)t="light";var d=t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme: dark)").matches);var r=document.documentElement;r.dataset.theme=d?"dark":"light";r.dataset.motion=p.motion||"system";r.dataset.density=p.density||"comfortable";}catch(e){document.documentElement.dataset.theme="light";}})();`;
