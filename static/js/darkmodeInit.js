document.addEventListener('DOMContentLoaded', function() {
  const options = {
    bottom: '20px',
    right: '20px',
    left: 'unset',
    time: '0.5s',
    mixColor: '#fff',
    backgroundColor: '#121212',
    buttonColorDark: '#100f2c',
    buttonColorLight: '#fff',
    saveInCookies: true,
    label: '☾',
    autoMatchOsTheme: true
  };
  const darkmode = new Darkmode(options);
  darkmode.showWidget();

  // Immediately apply custom styling to the dark mode button
  const btn = document.querySelector('.darkmode-toggle');
  if (btn) {
    btn.style.backgroundColor = '#100f2c';
    btn.style.color = '#fff';
    btn.style.borderRadius = '50%';
    btn.style.border = '2px solid #fff';
    btn.style.padding = '10px';
    btn.style.boxShadow = '0 4px 15px rgba(0,0,0,0.6)';
    btn.style.fontSize = '1.5rem';
    btn.style.cursor = 'pointer';
    btn.style.transition = 'all 0.3s ease';
  }
  
  // Immediately update the body class based on the saved dark mode state
  if (darkmode.isActivated()) {
    document.body.classList.add('dark-mode');
  } else {
    document.body.classList.remove('dark-mode');
  }
});
