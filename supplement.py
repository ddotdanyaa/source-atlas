import atlas
atlas.CORPUS='supplement.txt'
atlas.LIMIT_MB=2048
atlas.EXT.update('.md .mdx .rst .txt .ipynb .json .html .sql .lua .ex .exs .dart .jl .r .R .csx .ps1 .zig .vue .clj .exs .hs'.split())
atlas.main()
