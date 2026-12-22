import { reactive } from "vue";
export const bus = reactive({ toast: null as null | { line: number } });
