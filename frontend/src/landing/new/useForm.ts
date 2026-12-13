import { type InjectionKey, inject } from "vue";

import type { NewDraftForm } from "./newDraft";

export const FORM: InjectionKey<NewDraftForm> = Symbol("new draft form");

export function useForm(): NewDraftForm {
  return inject(FORM)!;
}
