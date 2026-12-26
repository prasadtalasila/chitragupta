import { afterEach, expect, it } from "vitest";

import { useOpener } from "@/versions/opener";

import { find } from "./backups-dom";
import { unmountAll } from "./helpers";

afterEach(unmountAll);

it("gives focus back to the button that opened a dialog, but never takes it from one opened since", () => {
  document.body.innerHTML = '<button id="from"></button><div id="closing"><button></button></div><button id="next"></button>';
  const { opened, closed } = useOpener();
  const close = () => {
    const event = new Event("close", { cancelable: true });
    Object.defineProperty(event, "target", { value: find("#closing") });
    closed(event);
    return document.activeElement!.id;
  };
  find("#from").focus();
  opened();
  find("#closing button").focus();
  expect(close()).toBe("from");
  find("#next").focus();
  expect(close()).toBe("next");
});
