-- Drop the `csl` path from the metadata once citeproc has read it.
--
-- `--csl` sets the `csl` metadata field, and a writer that prints the
-- metadata (Markdown) prints it: a temporary copy of the style that no
-- longer exists after the render, a new name every run, or a path on
-- the rendering machine. Runs after `--citeproc` (argv order is filter
-- order), so the citations are already formatted with the style.
function Meta(meta)
  meta.csl = nil
  return meta
end
