import { mountSiteChrome } from "./core.js?v=8e5b60f9ad";

// Every home-page section is printed into the document at build time, so this
// page makes no data request and reads the same with or without JavaScript.
mountSiteChrome("home");
