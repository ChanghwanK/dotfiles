return {
    "folke/persistence.nvim",
    event = "BufReadPre", -- 파일 열기 전에 로드
    opts = {
        dir = vim.fn.stdpath("state") .. "/sessions/", -- 세션 저장 경로
        need = 1, -- 최소 1개 버퍼가 있어야 세션 저장
    },
    init = function()
        -- 세션 저장 직전: 이름 없는 버퍼 및 특수 buftype 버퍼 정리
        vim.api.nvim_create_autocmd("User", {
            pattern = "PersistenceSavePre",
            callback = function()
                -- :mksession은 인자 목록(arglist)을 항상 $argadd로 저장한다. kubectl edit·git commit 같은
                -- 임시 파일로 nvim을 띄우면 그 경로가 세션에 남아, 파일이 지워진 뒤에도 복원 때마다
                -- 빈 탭으로 되살아난다. 버퍼 목록은 badd로 따로 저장되므로 인자 목록은 비운다.
                pcall(vim.cmd, "silent! %argdelete")
                -- 특수 창(explorer, 빈 창 등)을 먼저 닫아야 세션에 split이 남지 않음
                for _, win in ipairs(vim.api.nvim_list_wins()) do
                    local buf = vim.api.nvim_win_get_buf(win)
                    if vim.api.nvim_buf_is_valid(buf) then
                        local name = vim.api.nvim_buf_get_name(buf)
                        local bt = vim.bo[buf].buftype
                        local ft = vim.bo[buf].filetype
                        if name == "" or bt ~= "" or ft:match("^snacks_") then
                            pcall(vim.api.nvim_win_close, win, false)
                        end
                    end
                end
                -- 남은 특수 버퍼 삭제
                for _, buf in ipairs(vim.api.nvim_list_bufs()) do
                    if vim.api.nvim_buf_is_loaded(buf) then
                        local name = vim.api.nvim_buf_get_name(buf)
                        local bt = vim.bo[buf].buftype
                        if name == "" or bt ~= "" then
                            pcall(vim.api.nvim_buf_delete, buf, { force = true })
                        end
                    end
                end
            end,
        })

        -- $TMPDIR의 임시 파일(kubectl edit, git commit 메시지 등)로 띄운 nvim은 세션을 저장하지 않는다.
        -- 저장하면 같은 cwd의 작업 세션을 임시 파일 하나짜리 세션으로 덮어쓴다.
        local tmp = vim.fn.resolve(vim.env.TMPDIR or "/tmp"):gsub("/$", "")
        for _, arg in ipairs(vim.fn.argv()) do
            local path = vim.fn.resolve(vim.fn.fnamemodify(arg, ":p"))
            if path:find(tmp, 1, true) == 1 or path:find("/.git/", 1, true) then
                vim.api.nvim_create_autocmd("VimEnter", {
                    callback = function() pcall(function() require("persistence").stop() end) end,
                })
                break
            end
        end

        -- nvim을 인자 없이 실행한 경우에만 자동 복원
        if vim.fn.argc() == 0 then
            vim.api.nvim_create_autocmd("VimEnter", {
                nested = true,
                callback = function()
                    require("persistence").load()
                end,
            })
        end
    end,
}
