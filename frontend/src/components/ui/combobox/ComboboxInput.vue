<script setup lang="ts">
import type { ComboboxInputEmits, ComboboxInputProps } from "reka-ui"
import type { HTMLAttributes } from "vue"
import { reactiveOmit } from "@vueuse/core"
import { cn } from "@/lib/utils"
import { ComboboxInput, useForwardPropsEmits } from "reka-ui"

defineOptions({
  inheritAttrs: false,
})

const props = defineProps<ComboboxInputProps & {
  class?: HTMLAttributes["class"]
}>()

const emits = defineEmits<ComboboxInputEmits>()

const delegatedProps = reactiveOmit(props, "class")

const forwarded = useForwardPropsEmits(delegatedProps, emits)
</script>

<!-- The registry's copy wraps the input in a command palette's search row; a filter needs the input alone. -->
<template>
  <ComboboxInput
    data-slot="combobox-input"
    :class="cn(
      'placeholder:text-muted-foreground flex h-8 w-full rounded-md border border-input bg-transparent px-2 text-sm disabled:cursor-not-allowed disabled:opacity-50',
      props.class,
    )"
    v-bind="{ ...$attrs, ...forwarded }"
  >
    <slot />
  </ComboboxInput>
</template>
