return {
    "utilyre/barbecue.nvim",
    name = "barbecue",
    enabled = false, -- 파일 경로는 lualine(하단 상태줄)으로 옮김. 상단 경로줄을 되살리려면 true
    version = "*",
    dependencies = {
      "SmiteshP/nvim-navic",
      "nvim-tree/nvim-web-devicons",
    },
    event = "LspAttach", -- LSP가 붙을 때 로드됨
    opts = function()
      -- 다크 rose-pine: 경로줄을 탭줄의 현재 탭과 같은 툴바 띠 색으로 칠한다 (bufferline.lua active와 같은 값)
      -- barbecue는 normal을 모든 조각(아이콘, 구분자, 오른쪽 빈칸)에 합치므로 normal 하나로 줄 전체가 칠해진다.
      -- 테이블로 주면 auto 테마의 normal을 통째로 덮으므로 Normal의 fg를 다시 넣는다
      local theme = "auto"
      if vim.g.nvim_theme == "rose-pine" and vim.o.background == "dark" then
        theme = {
          normal = {
            fg = vim.api.nvim_get_hl(0, { name = "Normal", link = false }).fg,
            bg = "#2f3341",
          },
        }
      elseif vim.g.nvim_theme == "onedark_pro" then
        -- 활성 탭(#414858)과 본문(#282c34) 사이 밝기의 띠를 깔고, 폴더 < 파일명 < 현재 위치를 색으로 나눈다
        theme = {
          normal = { fg = "#abb2bf", bg = "#323844" },
          dirname = { fg = "#9da5b4" },
          separator = { fg = "#7f848e" },
          basename = { fg = "#ffffff", bold = true },
          context = { fg = "#61afef" },
        }
      end
      return {
        theme = theme,
        symbols = { separator = "›" }, -- 기본 글리프는 폭이 넓어 다음 글자에 붙어 보인다
        attach_navic = false,   -- lsp.lua에서 navic.attach() 직접 호출 중이므로 중복 방지
        show_dirname = true,    -- 상위 디렉토리 표시 (~/workspace/project/cmd)
        show_basename = true,   -- 파일명 표시 (main.go)
        show_modified = true,   -- 수정 여부 표시
        -- VS Code처럼 경로 구분자 스타일
        separator = "  ",
        lead_custom_section = function()
          return " "
        end,
      }
    end,
  }
