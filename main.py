from src.processing import DataProcessor

proc = DataProcessor(
                    afisha_path = 'data/data-analyst-afisha.csv',
                    courses_path = 'data/final_tickets_tenge_df.csv')

pre_df = proc.load_csv_afisha()
tenge_courses = proc.load_csv_courses()

df = proc.preprocess(df = pre_df, tenge_courses = tenge_courses)

df_client_profile = proc.create_profile(df = df)

proc.event_calc(df_client_profile = df_client_profile)
proc.device_calc(df_client_profile = df_client_profile)
proc.region_calc(df_client_profile = df_client_profile)
proc.two_and_more_event(df_client_profile = df_client_profile)
proc.two_and_more_device(df_client_profile = df_client_profile)
proc.two_and_more_region(df_client_profile = df_client_profile)
#proc.user_behaviour(df_client_profile = df_client_profile) # график: "Распределение средней суммы в рублях по категориям: совершивших 1 заказ и 2 и более заказа"
proc.day_week_analysis(df_client_profile = df_client_profile)
proc.phik_corr(df_client_profile = df_client_profile)
proc.phik_corr_segment(df_client_profile = df_client_profile)

event_stat = proc.event_calc(df_client_profile)
device_stat = proc.device_calc(df_client_profile)
region_stat = proc.region_calc(df_client_profile)
corr = proc.phik_corr(df_client_profile)

proc.final_conclusions(df_client_profile, event_stat, device_stat, region_stat, corr)