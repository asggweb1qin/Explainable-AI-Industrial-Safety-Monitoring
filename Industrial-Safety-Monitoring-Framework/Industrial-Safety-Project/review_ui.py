"""Native accessible review actions and session-local drafting controls."""
import event_review

ACTIONS = (
    ("Acknowledge","Acknowledged","ack","Confirm you have seen this observation. It does not mean an issue is resolved."),
    ("Escalate Issue","Escalated","escalate","Flag the observation for further investigation. This stores a local flag; no external notification is sent."),
    ("False Positive","Marked false positive","false","Document why you verified that the recorded observation was incorrect."),
    ("No Action Required","No action required","none","Document why no further action is needed. This is not a safety certification."),
)
LABELS={item[1]:item for item in ACTIONS}
QUICK_NOTES=("Confirmed reading","Under inspection","Routine test","External trigger")
DEFAULT_ACTION=ACTIONS[0][1]


def set_action(state,prefix,action):
    state[prefix+"_action"]=action
    state[prefix+"_confirm"]=False


def append_note(state,prefix,tag):
    key=prefix+"_note"
    current=str(state.get(key,""))
    existing={part.strip().rstrip(".") for part in current.split(";")}
    if tag not in existing:
        addition=("; " if current.strip() else "")+tag
        if len(current)+len(addition)>1000:
            state[prefix+"_draft_notice"]="The quick note would exceed the 1,000-character limit."
            return
        state[key]=current+addition
        state[prefix+"_confirm"]=False


def clear_draft(state,prefix):
    state[prefix+"_action"]=DEFAULT_ACTION
    state[prefix+"_note"]=""
    state[prefix+"_confirm"]=False
    state.pop(prefix+"_draft_notice",None)


def reset_confirmation(state,prefix):
    state[prefix+"_confirm"]=False


def render_review(st,record,page_key):
    """Render one review draft. No writes until a confirmed save."""
    ident=int(record[1])
    prefix=f"{page_key}_review_{ident}"
    state=st.session_state
    state.setdefault(prefix+"_action",DEFAULT_ACTION)
    state.setdefault(prefix+"_note","")
    state.setdefault(prefix+"_confirm",False)
    action=state[prefix+"_action"]
    if action not in LABELS:
        action=DEFAULT_ACTION
        state[prefix+"_action"]=action

    st.markdown("**Review action**")
    with st.container(key="cp2_review_actions"):
        columns=st.columns(4)
        for col,(label,value,icon,_) in zip(columns,ACTIONS):
            with col:
                with st.container(key="cp2_review_card_"+icon):
                    st.button(label,key=prefix+"_choice_"+icon,type="primary" if action==value else "secondary",
                              use_container_width=True,on_click=set_action,args=(state,prefix,value))
        st.caption(LABELS[action][3])

    required=action in event_review.REASON_REQUIRED
    with st.container(key="cp2_review_notes"):
        note=st.text_area("Review note"+(" (required)" if required else " (optional)"),
                          key=prefix+"_note",max_chars=1000,height=100,
                          placeholder="Add notes, observations, or inspection details…",
                          on_change=reset_confirmation,args=(state,prefix))
        with st.container(key="cp2_review_quick_notes"):
            tags=QUICK_NOTES+("False alarm",) if action=="Marked false positive" else QUICK_NOTES
            for col,tag in zip(st.columns(len(tags)),tags):
                with col:
                    st.button("+ "+tag,key=prefix+"_tag_"+tag.replace(" ","_"),
                              use_container_width=True,on_click=append_note,args=(state,prefix,tag))
        notice=state.pop(prefix+"_draft_notice",None)
        if notice:
            st.warning(notice)

    with st.container(key="cp2_review_confirm",border=True):
        confirmed=st.checkbox("Confirm review of this live observation",key=prefix+"_confirm")
        st.caption("The review is saved separately. Original evidence, severity and equipment state remain unchanged.")

    with st.container(key="cp2_review_footer"):
        context,save,cancel=st.columns([3,1.4,1])
        context.caption("Local review · timestamp recorded on save")
        submitted=save.button("Save review",type="primary",key=prefix+"_save",
                              use_container_width=True,disabled=not confirmed or (required and not note.strip()))
        cancel.button("Cancel",key=prefix+"_cancel",use_container_width=True,
                      on_click=clear_draft,args=(state,prefix))
    if submitted:
        try:
            if not confirmed:
                raise ValueError("Confirm the review before saving.")
            event_review.review_event(ident,action,note)
        except Exception as exc:
            st.error(str(exc))
        else:
            state.pop(page_key+"_export_prepared_export",None)
            state[page_key+"_review_success"]=f"Review saved for Live #{ident}: {action}. Original evidence retained."
            st.rerun()
