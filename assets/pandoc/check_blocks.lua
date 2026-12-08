-- A textbook chapter's Check yourself block, `::: {.check}`, drawn as the
-- `checkbox` environment that assets/latex/chitragupta-check.tex defines.
-- LaTeX-bound writers only; every other writer keeps the div as written.
function Div(el)
  if not el.classes:includes("check") or not FORMAT:match("latex") then
    return nil
  end
  local blocks = { pandoc.RawBlock("latex", "\\begin{checkbox}") }
  for _, block in ipairs(el.content) do
    table.insert(blocks, block)
  end
  table.insert(blocks, pandoc.RawBlock("latex", "\\end{checkbox}"))
  return blocks
end
