import streamlit as st
import pandas as pd
import joblib
from pathlib import Path
from core import *
st.set_page_config(page_title='APPOINTMENT_NOSHOW_PREDICTION',layout='wide'); st.title('APPOINTMENT_NOSHOW_PREDICTION'); st.caption('Research prototype • supportive scheduling only')
page=st.sidebar.radio('Explore',['Prediction','Model comparison','Ablation','Fairness','Explainability','Impact simulator'])
if page=='Impact simulator':
    n=st.number_input('Monthly appointments',0,100000,1000); rate=st.slider('No-show rate',0.,1.,.2); effect=st.slider('Assumed fraction prevented',0.,1.,.25); cost=st.number_input('Value per recovered slot',0.,100000.,500.); a,b=impact(n,rate,effect,cost); st.metric('Potential recovered slots',f'{a:.1f}'); st.metric('Potential gross value',f'{b:,.2f}'); st.warning('Hypothetical scenario, not validated savings; intervention costs excluded.')
elif not Path('reports/model.joblib').exists(): st.info('Train on the public dataset first: python train.py data/appointments.csv')
else:
    @st.cache_resource
    def load(): return joblib.load('reports/model.joblib')
    b=load(); st.caption('Selected model: '+b['winner']+' | '+b['stage'])
    if page=='Prediction':
        with st.form('appointment'):
            age=st.number_input('Age',0,115,35); gender=st.selectbox('Recorded gender',['F','M']); s=st.date_input('Booking date'); a=st.date_input('Appointment date'); h=st.slider('Booking hour',0,23,10); flags={c:int(st.checkbox(c)) for c in RAW[4:-1]}; flags['Handcap']=st.number_input('Recorded disability category',0,4,0); submit=st.form_submit_button('Predict')
        if submit:
            try:
                x=features(pd.DataFrame([dict(Age=age,Gender=gender,ScheduledDay=f'{s}T{h:02}:00:00Z',AppointmentDay=str(a),**flags)]),b['enhanced']); predict=lambda z: b['calibrator'].predict(b['model'].predict_proba(z)[:,1])[0]; p=predict(x); st.metric('Estimated no-show probability',f'{p:.1%}'); st.write(intervention(p,b['threshold'])); changes={}
                for c in x.columns:
                    z=x.copy(); z[c]=b['reference'][c]; changes[c]=p-predict(z)
                st.bar_chart(pd.Series(changes,name='Probability difference')); st.caption('One-feature reference sensitivity, not causal or additive; reference values may be unrealistic.')
            except ValueError as e: st.error(str(e))
    else:
        file={'Model comparison':'models','Ablation':'ablation','Fairness':'fairness','Explainability':'importance'}[page]; df=pd.read_csv('reports/'+file+'.csv'); st.dataframe(df); 
        if page=='Model comparison': st.bar_chart(df.set_index('model')[['pr_auc','roc_auc','f1']]); st.caption('Selection uses validation PR-AUC, not test metrics.')
        if page=='Explainability': st.bar_chart(df.set_index('feature')); st.caption('Permutation importance measures predictive association, not causation.')
        if page=='Fairness': st.caption('Group metrics are descriptive, not proof of fairness. Never deny appointments based on predictions.')
