import "@/styles/base.css";
import { createApp } from "vue";
import Wf from "./Wf.vue";
localStorage.setItem("chitragupta.cards.edit", JSON.stringify({ hidden: false, off: [], filter: { Verbatim: (window as any).SCENE.filter ?? [] } }));
createApp(Wf).mount("#app");
