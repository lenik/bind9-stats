# bash completion for accesslog

_accesslog()
{
	local cur prev words cword
	_init_completion || return

	local cmds="archive stats version"
	local i=1 cmd=
	while [[ $i -lt $cword ]]; do
		case ${words[i]} in
		-v|--verbose|-q|--quiet|-h|--help) ;;
		--timezone)
			((i++))
			;;
		-*)
			;;
		*)
			cmd=${words[i]}
			break
			;;
		esac
		((i++))
	done

	if [[ -z $cmd ]]; then
		if [[ $cur == -* ]]; then
			COMPREPLY=($(compgen -W '--verbose --quiet --timezone --help' -- "$cur"))
		else
			COMPREPLY=($(compgen -W "$cmds" -- "$cur"))
		fi
		return
	fi

	case $cmd in
	archive)
		if [[ $cur == -* ]]; then
			COMPREPLY=($(compgen -W '--outdir --date --mtime --delete --zstd --help -o -z' -- "$cur"))
			return
		fi
		case $prev in
		-o|--outdir)
			_filedir -d
			return
			;;
		--date)
			return
			;;
		esac
		_filedir
		;;
	stats)
		if [[ $cur == -* ]]; then
			COMPREPLY=($(compgen -W '--indir --outdir --years --months --help -i -o -y -m' -- "$cur"))
			return
		fi
		case $prev in
		-i|--indir|-o|--outdir)
			_filedir -d
			return
			;;
		esac
		;;
	version)
		;;
	esac
}

complete -F _accesslog accesslog
