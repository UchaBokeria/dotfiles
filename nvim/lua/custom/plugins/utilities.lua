return {
 {
  'gruvw/strudel.nvim',
  build = 'npm ci',
  config = function()
   require('strudel').setup {
    filetypes = { 'strudel', 'str' },
   }
  end,
 },
 {
  'startup-nvim/startup.nvim',
  dependencies = { 'nvim-telescope/telescope.nvim', 'nvim-lua/plenary.nvim', 'nvim-telescope/telescope-file-browser.nvim' },
  priority = 100,
  lazy = false,
  config = function()
   require('startup').setup {
    -- Choose a theme (basic, dashboard, or empty)
    theme = 'evil',

    -- Configure sections
    sections = {
     {
      type = 'text',
      title = 'Header',
      align = 'center',
      fold_section = false,
      margin = 5,
      content = {
       'Welcome to Neovim',
      },
     },
     {
      type = 'mapping',
      title = 'Quick links',
      align = 'center',
      fold_section = false,
      margin = 5,
      content = {
       { ' Find File', 'Telescope find_files', '<leader>ff' },
       { ' Recent Files', 'Telescope oldfiles', '<leader>of' },
       { ' File Browser', 'Telescope file_browser', '<leader>fb' },
      },
     },
    },

    options = {
     mapping_keys = true, -- Display mapping (e.g. <leader>ff)
     cursor_column = 0.5, -- Cursor column (0 to 1, 0 being left, 0.5 center)
     empty_lines_between_mappings = true,
     disable_statuslines = true,
     paddings = { 1, 3, 3, 0 },
    },

    mappings = {
     execute_command = '<CR>',
     open_file = 'o',
     open_file_split = '<c-o>',
     open_section = '<TAB>',
     open_help = '?',
    },

    colors = {
     background = '#1f2227',
     folded_section = '#56b6c2',
    },

    parts = { 'section_1', 'section_2' },
   }
  end,
 },
 { 'mg979/vim-visual-multi' },
 {
  'rcarriga/nvim-notify',
  config = function()
   require('notify').setup {}

   local real_notify = vim.notify

   vim.notify = function(msg, level, opts)
    local ft = vim.bo.filetype
    local name = vim.api.nvim_buf_get_name(0)

    if ft == 'strudel' or name:match '%.str$' or name:match 'strudel' then
     return
    end

    return real_notify(msg, level, opts)
   end
  end,
 },
 {
  'ThePrimeagen/harpoon',
  branch = 'harpoon2',
  dependencies = { 'nvim-lua/plenary.nvim' },
 },
 {
  'akinsho/toggleterm.nvim',
  version = '*',
  config = function()
   require('toggleterm').setup {
    direction = 'vertical',
    size = 70,
    start_in_insert = true,
    persist_mode = true, -- keep in insert mode if you left it that way
    close_on_exit = false, -- don't kill terminal on close
    shell = vim.o.shell, -- use default shell
    shading_factor = 2,
   }

   -- Esc to normal mode in terminal
   vim.keymap.set('t', '<Esc>', [[<C-\><C-n>]], { noremap = true })

   -- Toggle terminal with <leader>`
   vim.keymap.set('n', '<leader>`', '<cmd>ToggleTerm<CR>', { desc = 'Toggle terminal' })
   vim.keymap.set('t', '<leader>`', [[<C-\><C-n><cmd>ToggleTerm<CR>]], { desc = 'Toggle terminal (from term)' })
  end,
 },
 'ThePrimeagen/vim-be-good',
 {
  'NickvanDyke/opencode.nvim',
  dependencies = { 'folke/snacks.nvim' },
  -- The plugin has no setup(): it reads vim.g.opencode_opts.
  init = function()
   vim.g.opencode_opts = {
    contexts = {
     ['@project'] = function()
      return vim.fn.system 'git ls-files'
     end,
    },
    prompts = {
     explain_cursor = { prompt = 'Explain the code: @this', submit = true },
     refactor = { prompt = 'Refactor this: @this', submit = true },
     tests = { prompt = 'Generate tests for: @buffer', submit = true },
    },
   }
  end,
  keys = {
   -- Basic ask (improved with cursor context)
   {
    '<leader>oa',
    function()
     require('opencode').ask '@this: '
    end,
    desc = 'Ask opencode about cursor',
    mode = 'n',
   },
   -- Visual mode (unchanged, but consistent)
   {
    '<leader>oa',
    function()
     require('opencode').ask '@this: '
    end,
    desc = 'Ask opencode about selection',
    mode = 'v',
   },
   -- Toggle embedded terminal (useful if auto-fallback is false)
   {
    '<leader>ot',
    function()
     require('opencode').toggle()
    end,
    desc = 'Toggle embedded opencode',
    mode = 'n',
   },
   -- New session
   {
    '<leader>on',
    function()
     require('opencode').command 'session.new'
    end,
    desc = 'New opencode session',
    mode = 'n',
   },
   -- Scroll messages (use in opencode buffer)
   {
    '<S-C-u>',
    function()
     require('opencode').command 'session.half.page.up'
    end,
    desc = 'Scroll opencode messages up',
    mode = 'n',
   },
   {
    '<S-C-d>',
    function()
     require('opencode').command 'session.half.page.down'
    end,
    desc = 'Scroll opencode messages down',
    mode = 'n',
   },
   -- Select from prompts (normal and visual)
   {
    '<leader>op',
    function()
     require('opencode').select()
    end,
    desc = 'Select opencode prompt',
    mode = { 'n', 'v' },
   },
   -- Example custom: Explain near cursor
   {
    '<leader>oe',
    function()
     require('opencode').ask '@buffer\nExplain the code near the cursor:\n@this'
    end,
    desc = 'Explain code near cursor',
    mode = 'n',
   },
  },
 },
}
