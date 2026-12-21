"""Minimal JS scanner: yields ('str', start, end) for quoted string bodies and
('tpl', start, end) for template text chunks, skipping comments and regexes."""
import re
KW_BEFORE_REGEX={'return','typeof','case','do','else','in','of','new','delete','void','throw','instanceof','yield','await'}
def scan(s):
    i=0;n=len(s);out=[];stack=[];tstart=[]  # stack of brace depth for template ${}
    last=''  # last significant token type: 'id','num','punc',')' etc
    lastword=''
    def regex_ok():
        if last in ('',  'punc'): return True
        if last=='id' and lastword in KW_BEFORE_REGEX: return True
        return False
    depth=0
    while i<n:
        c=s[i]
        if c in ' \t\r\n': i+=1; continue
        if s.startswith('//',i):
            j=s.find('\n',i); i=n if j<0 else j; continue
        if s.startswith('/*',i):
            j=s.find('*/',i+2); i=j+2; continue
        if c in '"\'':
            j=i+1
            while s[j]!=c:
                j+= 2 if s[j]=='\\' else 1
            out.append(('str',i+1,j)); i=j+1; last='str'; continue
        if c=='`' or (c=='}' and stack and stack[-1]==depth):
            if c=='}': stack.pop(); ts=tstart.pop()
            else: ts=i
            j=i+1; start=j
            while True:
                ch=s[j]
                if ch=='\\': j+=2; continue
                if ch=='`':
                    out.append(('tpl',start,j,ts)); j+=1; break
                if ch=='$' and s[j+1]=='{':
                    out.append(('tpl',start,j,ts)); stack.append(depth); tstart.append(ts); j+=2; break
                j+=1
            i=j; last='str' if s[j-1]=='`' else 'punc'; continue
        if c=='/' and regex_ok():
            j=i+1; incls=False
            while True:
                ch=s[j]
                if ch=='\\': j+=2; continue
                if ch=='[': incls=True
                elif ch==']': incls=False
                elif ch=='/' and not incls: break
                elif ch=='\n': raise SyntaxError('regex newline at %d'%i)
                j+=1
            j+=1
            while j<n and (s[j].isalnum()): j+=1
            i=j; last='re'; continue
        m=re.compile(r'[A-Za-z_$\u0080-￿][\w$\u0080-￿]*').match(s,i)
        if m: lastword=m.group(); last='id'; i=m.end(); continue
        m=re.compile(r'\d[\w.]*').match(s,i)
        if m: last='num'; i=m.end(); continue
        if c=='{': depth+=1
        elif c=='}': depth-=1
        if c in ')]': last=')'
        elif c=='.' : last='punc_dot'
        else: last='punc'
        if s.startswith('++',i) or s.startswith('--',i): last=')'; i+=2; continue
        i+=1
    assert not stack and depth==0, (stack,depth)
    return out
