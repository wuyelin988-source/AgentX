import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { CodeBlock } from './CodeBlock'
import { FileShareCard } from '@/components/chat/FileShareCard'
import { parseFileCards } from '@/components/chat/FileShareCard'

interface MarkdownProps {
  content: string
  streaming?: boolean
}

export function Markdown({ content, streaming }: MarkdownProps) {
  const { text, files } = parseFileCards(content)

  return (
    <div className="lx-prose">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          code({ className, children, ...props }) {
            const match = /language-(\w+)/.exec(className || '')
            const code = String(children).replace(/\n$/, '')
            if (match) {
              return <CodeBlock language={match[1]} code={code} />
            }
            return (
              <code className="px-1.5 py-0.5 bg-[#f3f3f5] dark:bg-white/10 rounded text-[12.5px] text-[#e0502b] dark:text-orange-400 font-mono" {...props}>
                {children}
              </code>
            )
          },
          pre({ children }) {
            return <>{children}</>
          },
          // Blockquote with warm accent border
          blockquote({ children }) {
            return (
              <blockquote className="my-2 pl-3.5 border-l-[3px] border-[#5d63f0]/40 dark:border-[#5d63f0]/60 bg-[#5d63f0]/[0.03] dark:bg-[#5d63f0]/[0.06] rounded-r-lg py-2 pr-3 text-[13.5px] text-gray-600 dark:text-gray-300">
                {children}
              </blockquote>
            )
          },
          // Table with refined styling
          table({ children }) {
            return (
              <div className="overflow-x-auto my-3 rounded-xl border border-gray-200/80 dark:border-gray-700/60 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
                <table className="w-full text-xs">{children}</table>
              </div>
            )
          },
          thead({ children }) {
            return <thead className="bg-[#f8f9fa] dark:bg-gray-800/60 border-b border-gray-100 dark:border-gray-700/50">{children}</thead>
          },
          th({ children }) {
            return (
              <th className="px-3 py-2 text-left font-semibold text-gray-700 dark:text-gray-200 text-[11.5px] uppercase tracking-wider">
                {children}
              </th>
            )
          },
          td({ children }) {
            return (
              <td className="px-3 py-2 border-b border-gray-50 dark:border-gray-800/30 text-gray-600 dark:text-gray-300">
                {children}
              </td>
            )
          },
          // List with refined dot style
          ul({ children }) {
            return <ul className="my-1.5 space-y-1 list-none pl-0">{children}</ul>
          },
          li({ children }) {
            return (
              <li className="flex items-start gap-2 text-[13.5px] leading-6">
                <span className="mt-[7px] h-[5px] w-[5px] rounded-full bg-[#5d63f0]/40 dark:bg-[#5d63f0]/60 shrink-0" />
                <span className="flex-1">{children}</span>
              </li>
            )
          },
          // Headings with clear hierarchy
          h1({ children }) {
            return <h1 className="text-[17px] font-bold mt-4 mb-2 text-gray-800 dark:text-gray-100 leading-tight">{children}</h1>
          },
          h2({ children }) {
            return <h2 className="text-[15px] font-semibold mt-3 mb-1.5 text-gray-800 dark:text-gray-100 leading-tight">{children}</h2>
          },
          h3({ children }) {
            return <h3 className="text-[14px] font-semibold mt-2.5 mb-1 text-gray-700 dark:text-gray-200 leading-tight">{children}</h3>
          },
          // Paragraph
          p({ children }) {
            return <p className="text-[13.5px] leading-[1.75] text-gray-700 dark:text-gray-300 my-1">{children}</p>
          },
          // Strong
          strong({ children }) {
            return <strong className="font-semibold text-gray-800 dark:text-gray-100">{children}</strong>
          },
          // Links
          a({ href, children }) {
            if (href?.startsWith('open:')) {
              const SPLIT_PATH_RE = /[/\\]/
              const path = href.slice(5)
              const name = String(children) || path.split(SPLIT_PATH_RE).pop() || '文件'
              return (
                <FileShareCard
                  name={name.replace(/^查看\s*/, '')}
                  path={path}
                  className="my-2 not-prose"
                />
              )
            }
            return (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[#5d63f0] dark:text-[#5d63f0]/90 hover:underline underline-offset-2 decoration-[#5d63f0]/20 hover:decoration-[#5d63f0]/50 transition-colors duration-150"
              >
                {children}
              </a>
            )
          },
          // Horizontal rule
          hr() {
            return <hr className="my-3 border-none border-t border-gray-100 dark:border-gray-800/50" />
          },
          // Inline image
          img({ src, alt }) {
            return (
              <img
                src={src}
                alt={alt || ''}
                className="max-w-full rounded-lg my-2 shadow-sm border border-gray-100 dark:border-gray-800/50"
                loading="lazy"
              />
            )
          },
        }}
      >
        {text}
      </ReactMarkdown>

      {files.length > 0 && (
        <div className="space-y-2 mt-3 not-prose">
          {files.map((f) => (
            <FileShareCard key={f.path} name={f.name} path={f.path} size={f.size} />
          ))}
        </div>
      )}

      {streaming && (
        <span className="lx-streaming-cursor" />
      )}
    </div>
  )
}

export default Markdown
