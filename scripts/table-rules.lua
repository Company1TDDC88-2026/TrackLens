-- Draw a horizontal rule between the body rows of every table, and let inline
-- code break after "/", ".", "?", "=" and "_" (LaTeX/PDF only).
if not FORMAT:match('latex') then return {} end

local function latex_of(inline)
  local latex = pandoc.write(pandoc.Pandoc({pandoc.Plain({inline})}), 'latex')
  return (latex:gsub('%s+$', ''))
end

-- LaTeX never breaks inside \texttt, so a long path or route runs over the
-- next table column or past the margin. Code is written as usual, with a
-- break allowed after each separator.
local function breakable_code(code)
  local latex = latex_of(code)
  latex = latex:gsub('([/.?=])', '%1\\allowbreak{}')
  latex = latex:gsub('\\_', '\\_\\allowbreak{}')
  return pandoc.RawInline('latex', latex)
end

local function rule_between_rows(tbl)
  local latex = pandoc.write(pandoc.Pandoc({tbl}), 'latex')
  local head, body = latex:match('^(.-\\endlastfoot\n)(.*)$')
  if not head then return nil end
  -- Every row ends with "\\" at the end of a line; add a rule after each,
  -- then drop the one after the last row (the bottom rule follows there).
  body = body:gsub('\\\\\n', '\\\\ \\midrule\\noalign{}\n')
  body = body:gsub('\\\\ \\midrule\\noalign{}\n(\\end{longtable})', '\\\\\n%1')
  return pandoc.RawBlock('latex', head .. body)
end

return {
  {
    traverse = 'topdown',
    -- soul's \st cannot rebuild struck-through text with a break inside it,
    -- and a heading's PDF bookmark needs its code as text: both stay as they are.
    Header = function(header) return header, false end,
    Strikeout = function(struck) return struck, false end,
    Code = breakable_code,
  },
  {Table = rule_between_rows},
}
