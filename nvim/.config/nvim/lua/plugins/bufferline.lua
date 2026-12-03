-- lua/plugins/bufferline.lua

-- 탭바 색은 colorscheme을 따라가지 않고 아래 hex로 고정되므로, 테마별로 색 세트를 둔다.
-- 다크 rose-pine은 사각 탭 + 세로선, 나머지는 사선(slope) 구분자를 쓴다.
local function tab_colors()
  if vim.g.nvim_theme == "rose-pine" then
    local p = require("rose-pine.palette")
    if vim.o.background == "dark" then
      -- 다크(main): 어두운 탭바(surface) 위에 사각 탭을 얇은 세로선(▏)으로 나누고,
      -- 현재 탭과 경로줄(barbecue)을 같은 툴바 띠 색으로 칠해 한 덩어리로 잇는다 (Chrome 방식).
      -- 탭 띠(#1f1d2e) → 현재 탭·경로줄(#2f3341) → 본문(#282c34, Ghostty 배경) 세 단계로 경계를 만든다.
      -- 밑줄로 경계를 그으면 Ghostty가 글자 기준선 아래에 그어 글자 밑줄처럼 보여서 배경 단차를 쓴다.
      -- 띠 색을 바꾸면 barbecue.lua의 경로줄 bg도 함께 바꾼다.
      return {
        fill = p.surface,          -- #1f1d2e 탭바 (Ghostty 회색 탭바보다 어두워 경계가 생김)
        inactive = p.surface,
        inactive_fg = p.muted,
        visible_fg = p.subtle,
        active = "#2f3341",        -- 툴바 띠: 본문(#282c34)보다 한 단계 밝게
        active_fg = p.text,
        accent = p.iris,           -- 현재 탭 왼쪽 막대
        sep = p.highlight_med,     -- #403d52 탭 사이 세로선
      }
    end
    return {
      fill = p.overlay,          -- 탭바 빈 영역: 배경보다 한 단계 진한 띠
      inactive = p.surface,      -- 비활성 탭
      inactive_fg = p.subtle,
      visible_fg = p.text,
      active = p.gold,           -- 활성 탭: Dawn gold
      active_fg = p.text,        -- gold 위 흰 글자는 대비가 낮아 본문색을 쓴다
    }
  end
  if vim.g.nvim_theme == "onedark_pro" then
    -- 사선 탭, 활성 탭은 One Dark 선택색(#414858)
    return {
      fill = "#1b1e23",
      inactive = "#21252b",
      inactive_fg = "#7f848e",
      visible_fg = "#abb2bf",
      active = "#414858",
      active_fg = "#ffffff",
    }
  end
  return {
    fill = "#0f1115",
    inactive = "#11151c",
    inactive_fg = "#6b7280",
    visible_fg = "#9aa4b2",
    active = "#b48600",
    active_fg = "#ffffff",
  }
end

return {
  "akinsho/bufferline.nvim",
  enabled = true,
  event = "VeryLazy",
  dependencies = { "nvim-tree/nvim-web-devicons" },
  version = "*",
  opts = function()
    local c = tab_colors()
    -- 탭 하나는 여러 하이라이트 조각(아이콘, 경로 접두, 닫기 버튼, 수정·진단 표시)으로 그려진다.
    -- bg를 지정하지 않은 조각은 Normal(투명) 배경을 상속해 터미널 배경이 비치므로,
    -- 모든 조각에 상태별 배경(비활성·보임 = inactive, 현재 = active)을 준다.
    local parts = {}
    for _, base in ipairs({
      "close_button", "modified", "duplicate", "numbers", "pick",
      "diagnostic", "hint", "hint_diagnostic", "info", "info_diagnostic",
      "warning", "warning_diagnostic", "error", "error_diagnostic",
    }) do
      parts[base] = { bg = c.inactive }
      parts[base .. "_visible"] = { bg = c.inactive }
      parts[base .. "_selected"] = { bg = c.active }
    end
    parts.duplicate = { fg = c.inactive_fg, bg = c.inactive }
    parts.duplicate_visible = { fg = c.inactive_fg, bg = c.inactive }
    parts.duplicate_selected = { fg = c.visible_fg, bg = c.active }
    parts.close_button = { fg = c.inactive_fg, bg = c.inactive }
    parts.close_button_visible = { fg = c.inactive_fg, bg = c.inactive }
    parts.close_button_selected = { fg = c.active_fg, bg = c.active }
    -- 탭줄의 나머지 요소(탭페이지 표시, 잘림 표시, 들여쓰기)도 띠 색으로
    for _, name in ipairs({ "tab", "tab_close", "tab_separator", "indicator_visible", "trunc_marker", "offset_separator" }) do
      parts[name] = { bg = c.fill }
    end
    parts.tab_selected = { fg = c.active_fg, bg = c.active, bold = true }
    parts.tab_separator_selected = { fg = c.active, bg = c.fill }
    return {
      options = {
        mode = "buffers",
        style_preset = require("bufferline").style_preset.no_italic,
        -- 스타일: "slant" | "slope" | "thick" | "thin" | { 'any', 'any' }
        -- 세로선 색(sep)이 있는 색 세트는 칸 왼쪽 끝에 붙는 1/8 블록으로 얇은 구분선, 없으면 사선
        separator_style = c.sep and { "▏", "▏" } or "slope",
        always_show_bufferline = true,
        -- 같은 파일명이 여러 개여도 경로 접두(toe…/glo…/)를 붙이지 않는다. 전체 경로는 경로줄(barbecue)에서 본다
        show_duplicate_prefix = false,

        -- 활성 탭 표시: 강조색이 있으면 왼쪽 막대, 없으면 배경색만
        indicator = c.accent and { style = "icon", icon = "▎" } or { style = "none" },

        offsets = {
          {
            filetype = "snacks_layout_box",
            text = "Explorer",
            highlight = "BufferLineFill", -- Explorer 위 탭줄도 같은 띠 색
            text_align = "left",
            separator = true,
          },
        },
      },

      highlights = vim.tbl_extend("force", parts, {
        fill = { bg = c.fill },

        -- 비활성 탭
        background        = { fg = c.inactive_fg, bg = c.inactive },
        buffer_visible    = { fg = c.visible_fg, bg = c.inactive },

        -- 활성 탭
        buffer_selected    = { fg = c.active_fg, bg = c.active, bold = true, italic = false },
        indicator_selected = { fg = c.accent or c.active, bg = c.active },

        -- separator: 세로선이면 fg = 선 색, bg = 그 탭 색 / 사선이면 fg = fill 색, bg = 그 탭 색
        separator          = { fg = c.sep or c.fill, bg = c.inactive },
        separator_visible  = { fg = c.sep or c.fill, bg = c.inactive },
        separator_selected = { fg = c.sep or c.fill, bg = c.active },
      }),
    }
  end,
}
