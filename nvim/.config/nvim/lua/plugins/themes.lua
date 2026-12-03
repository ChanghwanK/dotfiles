-- ~/.config/nvim/lua/plugins/themes.lua
return {
  {
    -- Ghostty 터미널 테마(Ghostty Default Style Dark)에 맞춘 다크 변형. 라이트로 돌아갈 땐 variant/colorscheme을 dawn으로
    "rose-pine/neovim",
    name = "rose-pine",
    lazy = false,
    priority = 1000,
    enabled = vim.g.nvim_theme == "rose-pine",
    config = function()
      require("rose-pine").setup({
        variant = "main",      -- auto, main, moon, dawn
        dark_variant = "main", -- background=dark로 전환할 때 쓸 변형
        styles = {
          bold = true,
          italic = false,
          -- nvim이 배경을 칠하지 않게 해서 터미널(Ghostty) 배경과 정확히 일치시킨다
          transparency = true,
        },
        highlight_groups = {
          -- 기본 선택 색(#332d41)은 Ghostty 배경(#282c34)과 명도 차가 작아 선택 범위가 안 보인다.
          -- iris를 base에 40% 섞은 보라(#5d5172)로 올린다
          Visual = { bg = "iris", blend = 40 },
          VisualNOS = { bg = "iris", blend = 40 },
          -- 자동완성 메뉴 항목 글자: 기본 muted(#6e6a86)는 배경과 밝기가 비슷해 안 읽힌다 → 본문색
          BlinkCmpLabel = { fg = "text" },
          -- 입력과 맞는 글자는 기본이 본문색 굵게라, 항목 글자를 본문색으로 올리면 구분이 사라지므로 iris로
          BlinkCmpLabelMatch = { fg = "iris", bold = true },
          -- 떠 있는 창(시그니처 도움말, hover, 진단 등): transparency=true면 배경이 없어 본문 글자와 섞여 보인다.
          -- 어두운 면(surface)을 깔아 본문과 분리한다
          NormalFloat = { bg = "surface" },
          -- 테두리 선: highlight_high(#524f67)는 창 배경과 대비가 낮아 subtle(#908caa)로
          FloatBorder = { fg = "subtle", bg = "surface" },
          FloatTitle = { fg = "foam", bg = "surface", bold = true },
          -- 시그니처 도움말에서 지금 입력 중인 인자: 기본(#26233a)은 안 보여 Visual과 같은 보라로
          LspSignatureActiveParameter = { bg = "iris", blend = 40, bold = true },
        },
      })
      vim.cmd("colorscheme rose-pine-main")
    end,
  },
  {
    "sainnhe/gruvbox-material",
    lazy = false,
    priority = 1000,
    enabled = vim.g.nvim_theme == "gruvbox-material",
    config = function()
      -- 옵션 설정 (취향에 따라 변경 가능)
      vim.g.gruvbox_material_background = "hard"     -- hard, medium, soft
      vim.g.gruvbox_material_foreground = "material" -- material, mix, original
      vim.g.gruvbox_material_enable_italic = 0
      vim.g.gruvbox_material_disable_italic_comment = 1
      vim.g.gruvbox_material_enable_bold = 1
      vim.g.gruvbox_material_transparent_background = 0 -- 1로 설정시 배경 투명

      -- 테마 적용
      vim.cmd("colorscheme gruvbox-material")
    end,
  },
  {
    "catppuccin/nvim",
    name = "catppuccin",
    priority = 1000,
    enabled = vim.g.nvim_theme == "catppuccin",
    config = function()
      require("catppuccin").setup({
        flavour = "macchiato", -- latte, frappe, macchiato, mocha
        transparent_background = true,
        float = { transparent = true },
        term_colors = true,
        custom_highlights = function(colors)
          return {
            -- Helm/Go template {{ }} 내부를 노란색으로 하이라이팅
            ["@punctuation.bracket.gotmpl"] = { fg = colors.yellow },   -- {{ }} {{- -}}
            ["@punctuation.delimiter.gotmpl"] = { fg = colors.yellow }, -- . ,
            ["@variable.gotmpl"] = { fg = colors.yellow },             -- $var
            ["@variable.member.gotmpl"] = { fg = colors.yellow },      -- .Values.xxx 필드 체인
            ["@function.gotmpl"] = { fg = colors.yellow },             -- 함수 호출 (include 등)
            ["@function.builtin.gotmpl"] = { fg = colors.yellow },     -- len, eq, print 등
            ["@keyword.conditional.gotmpl"] = { fg = colors.yellow }, -- if, else, end, with
            ["@keyword.repeat.gotmpl"] = { fg = colors.yellow },     -- range, break, continue
            ["@keyword.directive.gotmpl"] = { fg = colors.yellow },  -- block, define
            ["@keyword.directive.define.gotmpl"] = { fg = colors.yellow },
            ["@operator.gotmpl"] = { fg = colors.yellow },             -- | = :=
            ["@string.gotmpl"] = { fg = colors.yellow },               -- "string"
            ["@string.special.symbol.gotmpl"] = { fg = colors.yellow },
            ["@number.gotmpl"] = { fg = colors.yellow },               -- 숫자
            ["@number.float.gotmpl"] = { fg = colors.yellow },
            ["@boolean.gotmpl"] = { fg = colors.yellow },              -- true, false
            ["@constant.builtin.gotmpl"] = { fg = colors.yellow },     -- nil
            ["@comment.gotmpl"] = { fg = colors.overlay0 }, -- 주석은 회색 유지
            -- LSP 참조 하이라이트: VS Code 스타일 링크 (밑줄 + 배경)
            LspReferenceText = { bg = colors.surface1, style = { "underline" } },
            LspReferenceRead = { bg = colors.surface1, style = { "underline" } },
            LspReferenceWrite = { bg = colors.surface1, style = { "underline", "bold" } },
          }
        end,
        integrations = {
          cmp = true,
          gitsigns = true,
          nvimtree = true,
          treesitter = true,
          telescope = true,
          snacks = { enabled = true },
          render_markdown = true,
          indent_blankline = {
            enabled = true,
            scope_color = "lavender",
            colored_indent_levels = false,
          },
          which_key = true,
        },
      })

      vim.cmd("colorscheme catppuccin")
    end,
  },
  {
    "olimorris/onedarkpro.nvim",
    priority = 1000, -- 로드 우선순위를 높여서 가장 먼저 로드되게 함
    enabled = vim.g.nvim_theme == "onedark_pro",
    config = function()
      require("onedarkpro").setup({
        -- 옵션 설정 (필요에 따라 주석 해제하여 사용)
        options = {
          transparency = false,         -- 배경 투명하게 (true/false)
          cursorline = true,            -- 커서 라인 강조
          lualine_transparency = false, -- lualine 투명하게
        },
        styles = {
          comments = "NONE",
          keywords = "NONE",
        },
        highlights = {
          -- Visual: 비주얼 모드 선택 영역 (이전 질문)
          Visual = { bg = "#264f78" },

          -- [추가] 들여쓰기 가이드라인 색상 (더 잘 보이게 수정)
          IblIndent = { fg = "#3E4452" }, -- 일반 들여쓰기 선 (밝은 회색)
          IblScope = { fg = "#E06C75" },  -- 현재 커서가 있는 블록의 선 (빨간색 강조)

          -- (혹시 구버전 플러그인을 쓸 경우를 대비한 호환성 설정)
          IndentBlanklineChar = { fg = "#3E4452" },
          IndentBlanklineContextChar = { fg = "#E06C75" },

          -- LSP 단어 강조 (snacks.words, LSP document highlight)
          -- 커서 위 단어와 같은 단어 전체를 파란 배경으로 표시
          LspReferenceText  = { bg = "#2d4270" },                        -- 읽기 참조
          LspReferenceRead  = { bg = "#2d4270" },                        -- 읽기 참조
          LspReferenceWrite = { bg = "#3d2a5e", bold = true },           -- 쓰기 참조 (보라빛으로 구분)

          -- -- 함수/메서드 호출 강조 (Treesitter + LSP semantic tokens)
          -- ["@function.call"] = { fg = "#E5C07B" },
          -- ["@method.call"] = { fg = "#E5C07B" },
          -- -- LSP semantic tokens (pyright 등이 treesitter를 덮어쓰는 경우 대비)
          -- ["@lsp.type.function"] = { fg = "#E5C07B" },
          -- ["@lsp.type.method"] = { fg = "#E5C07B" },
        }
      })
      -- 테마 적용 (변형: "onedark", "onelight", "onedark_vivid", "onedark_dark")
      vim.cmd("colorscheme onedark")
    end,
  },
  {
    "rebelot/kanagawa.nvim",
    priority = 1000,
    enabled = vim.g.nvim_theme == "kanagawa",
    config = function()
      require("kanagawa").setup({
        compile = true,   -- 컴파일을 활성화하여 시작 속도 향상
        undercurl = true, -- undercurl 지원 활성화
        commentStyle = { italic = false },
        functionStyle = {},
        keywordStyle = { italic = false },
        statementStyle = { bold = true },
        typeStyle = {},
        -- transparent = false,     -- 배경 투명 여부
        dimInactive = true,    -- 비활성 창 어둡게 하기
        terminalColors = true, -- 터미널 색상 정의
        -- theme = "dragon", -- 테마 선택: "wave", "dragon", "lotus"
        -- background = {    -- 배경 설정에 따른 테마 매핑
        --   dark = "dragon",
        --   light = "lotus"
        -- },
      })
      vim.cmd("colorscheme kanagawa-dragon")
    end,
  },
  {
    "morhetz/gruvbox",
    priority = 1000,
    enabled = vim.g.nvim_theme == "gruvbox",
    config = function()
      vim.g.gruvbox_contrast_dark = "hard" -- hard, medium, soft
      vim.g.gruvbox_italic = 0

      vim.cmd("colorscheme gruvbox")
    end,
  },
  {
    "mawkler/onedark.nvim",
    priority = 1000,
    enabled = vim.g.nvim_theme == "onedark",
    config = function()
      require("onedark").setup({
        comment_style = "none",
        keyword_style = "none",
        function_style = "none",
        variable_style = "none",
        dark_sidebar = true,
        dark_float = false,
        transparent = false,
        transparent_sidebar = false,
        hide_inactive_statusline = true,
        hide_end_of_buffer = true,
        highlight_linenumber = false,
        lualine_bold = false,
        msg_area_style = "none",
        sidebars = {},
        colors = {},
        overrides = function(c)
          return {}
        end,
      })
      vim.cmd([[colorscheme onedark]])
    end,
  },
  {
    "jacoborus/tender.vim",
    lazy = false,
    priority = 1000,
    enabled = vim.g.nvim_theme == "tender",
    config = function()
      -- tender 테마 적용
      vim.cmd("colorscheme tender")
    end,
  },
  {
    "Shatur/neovim-ayu",
    priority = 1000,
    enabled = vim.g.nvim_theme == "ayu",
    config = function()
      require("ayu").setup({
        mirage = true, -- true: ayu-mirage, false: ayu-dark
        terminal_colors = true,
        overrides = {},
      })
      vim.cmd("colorscheme ayu-mirage")
    end,
  },
  {
    "vague-theme/vague.nvim",
    priority = 1000,
    enabled = vim.g.nvim_theme == "vague",
    config = function()
      require("vague").setup({
        transparent = false,
        bold = true,
        italic = false,
        style = {
          boolean = "bold",
          number = "none",
          float = "none",
          error = "bold",
          comments = "none",
          conditionals = "none",
          functions = "none",
          headings = "bold",
          operators = "none",
          strings = "none",
          variables = "none",
          keywords = "none",
          keyword_return = "none",
          keywords_loop = "none",
          keywords_label = "none",
          keywords_exception = "none",
          builtin_constants = "bold",
          builtin_functions = "none",
          builtin_types = "bold",
          builtin_variables = "none",
        },
        plugins = {
          cmp = {
            match = "bold",
            match_fuzzy = "bold",
          },
          dashboard = {
            footer = "none",
          },
          lsp = {
            diagnostic_error = "bold",
            diagnostic_hint = "none",
            diagnostic_info = "none",
            diagnostic_ok = "none",
            diagnostic_warn = "bold",
          },
          neotest = {
            focused = "bold",
            adapter_name = "bold",
          },
          telescope = {
            match = "bold",
          },
        },
      })
      vim.cmd([[colorscheme vague]])
    end,
  },
  {
    -- 변형: zenwritten, neobones, rosebones, forestbones, nordbones, tokyobones, seoulbones, duckbones, zenburned, kanagawabones
    "zenbones-theme/zenbones.nvim",
    dependencies = { "rktjmp/lush.nvim" },
    lazy = false,
    priority = 1000,
    enabled = vim.g.nvim_theme == "zenbones",
    config = function()
      vim.o.background = "dark" -- light, dark
      vim.g.zenbones_italic_comments = false
      vim.g.zenbones_italic_strings = false
      vim.cmd("colorscheme zenbones")
    end,
  },
}
