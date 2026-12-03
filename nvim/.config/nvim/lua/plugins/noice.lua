return {
    "folke/noice.nvim",
    event = "VeryLazy",
    dependencies = {
      "MunifTanjim/nui.nvim",
    },
    opts = {
      lsp = {
        -- override markdown rendering so that **cmp** and other plugins use **Treesitter**
        override = {
          ["vim.lsp.util.convert_input_to_markdown_lines"] = true,
          ["vim.lsp.util.stylize_markdown"] = true,
          ["cmp.entry.get_documentation"] = true,
        },
      },
      -- you can enable a preset for easier configuration
      presets = {
        bottom_search = true, -- use a classic bottom cmdline for search
        command_palette = true, -- position the cmdline and popupmenu together
        long_message_to_split = true, -- long messages will be sent to a split
        inc_rename = false, -- enables an input dialog for inc-rename.nvim
        lsp_doc_border = true, -- hover 문서·시그니처 도움말에 테두리 (배경 투명 테마에서 창 경계를 분명히)
      },
      views = {
        hover = {
          -- rounded(╭─╮)는 선이 셀 가운데에 그려져, 셀 배경(창 배경색)이 선 바깥으로 반 칸 삐져나와
          -- 선이 안쪽으로 들어가 보이고 흐려진다. 셀 바깥 가장자리에 붙는 1/8 블록 문자로 선을 그려
          -- 창 배경이 선까지 꽉 차게 한다. 순서: 좌상, 위, 우상, 오른쪽, 우하, 아래, 좌하, 왼쪽
          border = { style = { "🭽", "▔", "🭾", "▕", "🭿", "▁", "🭼", "▏" } },
        },
      },
      -- 메시지 라우팅 설정 (옵션)
      routes = {
        {
          filter = {
            event = "msg_show",
            kind = "",
            find = "written",
          },
          opts = { skip = true }, -- "written" 메시지 숨김 (저장 시 뜨는 메시지)
        },
      },
    },
  }