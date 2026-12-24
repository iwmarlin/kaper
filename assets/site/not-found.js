import { mountSiteChrome } from "./core.js?v=9ae9786079";

mountSiteChrome("");

// The page is served at whatever address was not found, so its links resolve
// from the root of the site through <base>. A bare fragment would then leave
// the page; the skip link is given the address it is on.
const skipLink = document.querySelector(".skip-link");
if (skipLink) skipLink.href = `${window.location.pathname}${window.location.search}#main-content`;
