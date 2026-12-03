return {
    "neovim/nvim-lspconfig",
    dependencies = {
        "williamboman/mason.nvim",
        "williamboman/mason-lspconfig.nvim",
    },
    config = function()
        -- 1. Mason 설정
        require("mason").setup({
            ui = {
                icons = {
                    package_installed = "✓",
                    package_pending = "➜",
                    package_uninstalled = "✗"
                }
            }
        })

        -- 2. 전역 capabilities 설정 (blink.cmp)
        local capabilities = require("blink.cmp").get_lsp_capabilities()
        vim.lsp.config('*', { capabilities = capabilities })

        -- 3. 서버별 설정 (vim.lsp.config으로 마이그레이션)
        vim.lsp.config('pyright', {
            settings = {
                python = {
                    analysis = {
                        -- Django의 class Meta 패턴에서 필수적임
                        reportIncompatibleVariableOverride = false,
                    },
                },
            },
        })

        vim.lsp.config('gopls', {
            settings = {
                gopls = {
                    analyses = { unusedparams = true },
                    staticcheck = true,
                },
            },
        })

        vim.lsp.config('yamlls', {
            settings = {
                yaml = { keyOrdering = false },
            },
        })

        vim.lsp.config('helm_ls', {
            settings = {
                ['helm-ls'] = {
                    yamlls = {
                        path = "yaml-language-server",
                        config = {
                            yaml = {
                                schemas = {},
                                validate = false,
                                schemaStore = { enable = false },
                            },
                        },
                    },
                },
            },
        })

        -- JetBrains 공식 서버 (brew install --cask kotlin-lsp)
        -- JDK 17: Gradle 8.5 미만은 Java 21에서 실행되지 않음 (globals.lua의 JAVA_HOME은 21)
        vim.lsp.config('kotlin_lsp', {
            cmd = { "kotlin-lsp", "--stdio" },
            cmd_env = {
                JAVA_HOME = "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
            },
        })
        vim.lsp.enable('kotlin_lsp')

        vim.lsp.config('lua_ls', {
            settings = {
                Lua = {
                    diagnostics = { globals = { "vim" } },
                    hint = { arrayIndex = "Disable" }, -- 배열 순번 힌트([1], [01]) 숨김
                },
            },
        })

        vim.lsp.config('rust_analyzer', {
            settings = {
                ['rust-analyzer'] = {
                    check = { command = "clippy" },
                },
            },
        })
        vim.lsp.enable('rust_analyzer')

        -- 4. Mason-LSPConfig 설정
        require("mason-lspconfig").setup({
            ensure_installed = {
                "lua_ls",
                "pyright",
                "ts_ls",
                "html",
                "cssls",
                "gopls",
                "jdtls",
                "terraformls",
                "yamlls",
                "helm_ls",
            },
            automatic_enable = { exclude = { "kotlin_language_server" } }, -- kotlin_lsp로 대체
        })

        -- 5. Helm 템플릿 파일에서 yamlls 비활성화
        vim.api.nvim_create_autocmd({"BufRead", "BufNewFile"}, {
            pattern = {"*/templates/*.yaml", "*/templates/*.yml", "*/templates/*.tpl"},
            callback = function()
                local clients = vim.lsp.get_clients({ bufnr = 0 })
                for _, client in ipairs(clients) do
                    if client.name == "yamlls" then
                        vim.lsp.buf_detach_client(0, client.id)
                    end
                end
            end,
        })

        -- 6. 키맵 설정 (LSP 연결 시)
        vim.api.nvim_create_autocmd("LspAttach", {
            group = vim.api.nvim_create_augroup("UserLspConfig", {}),
            callback = function(ev)
                local opts = { buffer = ev.buf }
                local mapKey = require("utils.keyMapper").mapKey

                -- Neovim 0.11+ 내장 gr* 키맵 제거 (mini.clue 메뉴 충돌 방지)
                for _, key in ipairs({ "grn", "grr", "gra", "gri", "grt" }) do
                    pcall(vim.keymap.del, "n", key)
                    pcall(vim.keymap.del, "n", key, { buffer = ev.buf })
                end

                -- 정의로 이동 로직 (gd, Ctrl+클릭 공용)
                local function goto_definition()
                    local bufname = vim.api.nvim_buf_get_name(0)
                    if bufname:match("/templates/") then
                        local ok, helm = pcall(require, "utils.helm_values")
                        if ok and helm.try_goto_helm_value() then return end
                    end
                    vim.lsp.buf.definition()
                end

                mapKey("gd", goto_definition, "n", opts)

                -- Ctrl+클릭 / Cmd+클릭으로 정의로 이동 (VS Code 스타일)
                local function click_goto_definition()
                    local mouse_pos = vim.fn.getmousepos()
                    if mouse_pos.line > 0 then
                        vim.api.nvim_win_set_cursor(0, { mouse_pos.line, mouse_pos.column - 1 })
                    end
                    goto_definition()
                end
                vim.keymap.set("n", "<C-LeftMouse>", click_goto_definition, { buffer = ev.buf, desc = "Ctrl+클릭: 정의로 이동" })
                vim.keymap.set("n", "<D-LeftMouse>", click_goto_definition, { buffer = ev.buf, desc = "Cmd+클릭: 정의로 이동" })

                -- Inlay Hints (타입 힌트 인라인 표시)
                local client = vim.lsp.get_client_by_id(ev.data.client_id)
                if client and client.supports_method("textDocument/inlayHint") then
                    vim.lsp.inlay_hint.enable(true, { bufnr = ev.buf })
                end
                mapKey("<leader>ih", function()
                    vim.lsp.inlay_hint.enable(
                        not vim.lsp.inlay_hint.is_enabled({ bufnr = ev.buf }),
                        { bufnr = ev.buf }
                    )
                end, "n", { buffer = ev.buf, desc = "Inlay Hints 토글" })
                mapKey("K", vim.lsp.buf.hover, "n", opts)
                mapKey("<leader>rn", function()
                    return ":IncRename " .. vim.fn.expand("<cword>")
                end, "n", vim.tbl_extend("force", opts, { expr = true, desc = "Rename (inc-rename)" }))
                mapKey("<leader>ca", vim.lsp.buf.code_action, "n", opts)
                mapKey("gr", function()
                    local bufname = vim.api.nvim_buf_get_name(0)
                    if bufname:match("values%.yaml$") then
                        local ok, helm = pcall(require, "utils.helm_values")
                        if ok and helm.find_value_references() then return end
                    end
                    require("glance").open("references")
                end, "n", opts)
                mapKey("gi", function()
                    -- kotlin_language_server advertises implementation support but returns -32603 internally
                    local unsupported_fts = { kotlin = true, java = true }
                    if unsupported_fts[vim.bo.filetype] then
                        vim.notify("go-to-implementation not supported for " .. vim.bo.filetype, vim.log.levels.WARN)
                        return
                    end
                    require("glance").open("implementations")
                end, "n", opts)

                -- navic 연결 (barbecue를 위해)
                local client = vim.lsp.get_client_by_id(ev.data.client_id)
                if client and client.server_capabilities.documentSymbolProvider then
                    local navic_ok, navic = pcall(require, "nvim-navic")
                    if navic_ok then
                        navic.attach(client, ev.buf)
                    end
                end
            end,
        })
    end,
}
