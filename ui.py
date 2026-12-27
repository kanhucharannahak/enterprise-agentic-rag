import os,uuid,httpx,streamlit as st
st.title('Enterprise Knowledge Assistant')
if 'session' not in st.session_state: st.session_state.session=uuid.uuid4().hex
if 'messages' not in st.session_state: st.session_state.messages=[]
for role,text in st.session_state.messages: st.chat_message(role).write(text)
def ask(q,approved=False):
    r=httpx.post(os.getenv('API_URL','http://localhost:8000')+'/chat',headers={'X-API-Key':os.environ['APP_API_KEY']},json={'question':q,'session_id':st.session_state.session,'approved':approved},timeout=180); r.raise_for_status(); result=r.json()
    st.session_state.messages.append(('assistant',result['answer']))
    st.session_state.pending=q if result['needs_approval'] else None
    st.rerun()
if st.session_state.get('pending') and st.button('Approve read-only database query'): ask(st.session_state.pending,True)
if q:=st.chat_input('Ask about company policy, sales or service status'):
    st.session_state.messages.append(('user',q)); ask(q)
